"""第 04 章共享解析与校验模块（离线、只用标准库）。

本模块给正文示例与测试共用同一套规则，避免出现两处校验漂移：

- 从两种接口风格的响应中提取可见文本（extract_openai_completion /
  extract_anthropic_message）；
- 把任意切分的字节流还原为 SSE 事件（parse_sse_stream），再拼装增量文本
  （assemble_openai_stream / assemble_anthropic_stream），并用完成门槛
  （openai_stream_ready / anthropic_stream_ready）判断"这串事件能不能
  当成一次完整回答来用"；
- 对分诊输出做三层判定（classify_output：可解析 → 结构合规 → 契约合规）；
- 把 HTTP 状态码**与错误体**一起归类，并给出"是否重试"的教学判定
  （classify_http_error / should_retry）。

重要边界：
- validate_against_schema 是**有限的手写检查器**，不是通用 JSON Schema 实现，
  而且只服务本章的扁平分诊对象。它分两步走：先验证 Schema 本身的形状，
  再用它碰数据。Schema 形状要求：根只允许 type:"object"、properties、
  required、additionalProperties:false；每个 property 的子 Schema 只允许
  type:"string"/"boolean" 加 enum。出现嵌套 object/array、根级 enum、
  minLength 等任何其他关键字（哪怕数据里没有这个字段）一律抛 ValueError，
  而不是静默放行——宁可报错，也不假装验证了没验证的东西。
- parse_sse_stream 按 WHATWG SSE 规范解析行与事件，但只实现"还原完整事件"
  这一部分输入边界：注释行忽略；id:、retry: 字段不实现重连语义；
  UTF-8 BOM 不去除；Last-Event-ID 续传不在范围内。
- 组装函数只处理候选 0（choices[0]）；出现 index!=0 的候选表示 n>1 的
  多候选请求，本示例不管理并行候选，只记一条问题并忽略其文本。
- 契约规则（needs_human 双向依赖、invalid 固定输出、summary 长度）与
  第 03 章任务书一致，这里只做机械检查，不判断分类语义是否正确。
- should_retry 是教学判定，不实现退避计时、次数预算或请求队列；
  完整的可靠重试设计归第 27 章。
"""

import codecs
import json

# ---------------------------------------------------------------------------
# 与第 03 章任务书一致的常量（不要另造一套分类规则）
# ---------------------------------------------------------------------------

REQUIRED_FIELDS = frozenset({"category", "urgency", "summary", "needs_human"})
CATEGORY_ENUM = ("invalid", "complaint", "refund", "bug", "question", "other")
URGENCY_ENUM = ("high", "medium", "low")
SUMMARY_MAX = 40
INVALID_SUMMARIES = ("输入为空", "输入超过长度上限")

TRIAGE_SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": list(CATEGORY_ENUM)},
        "urgency": {"type": "string", "enum": list(URGENCY_ENUM)},
        "summary": {"type": "string"},
        "needs_human": {"type": "boolean"},
    },
    "required": sorted(REQUIRED_FIELDS),
    "additionalProperties": False,
}

# 本检查器只接受"本章扁平分诊对象"这一种 Schema 形状，其余一律明确拒绝。
_ROOT_SCHEMA_KEYWORDS = frozenset(
    {"type", "properties", "required", "additionalProperties"}
)
_PROPERTY_SCHEMA_KEYWORDS = frozenset({"type", "enum"})
_PROPERTY_TYPES = {"string": str, "boolean": bool}


# ---------------------------------------------------------------------------
# 有限的 Schema 校验（支持子集见模块 docstring）
# ---------------------------------------------------------------------------

def _require_flat_object_schema(schema):
    """验证 Schema 本身的形状，返回 properties；不在支持范围内抛 ValueError。

    这一步**与数据内容无关**：即使数据里根本没有出现某个字段，声明了
    本检查器不支持的关键字（嵌套 object/array、minLength、根级 enum…）
    也必须在这里报错。否则检查器会"声称检查了却没检查"，
    把未执行的约束当成已合规——那比报错危险得多。
    """
    if not isinstance(schema, dict):
        raise ValueError(f"Schema 应为对象，实际为 {type(schema).__name__}")

    for key in sorted(schema):
        if key not in _ROOT_SCHEMA_KEYWORDS:
            raise ValueError(
                "根 Schema 不支持关键字 "
                f"{key!r}：本检查器只支持 type/properties/required/"
                "additionalProperties"
            )
    if schema.get("type") != "object":
        raise ValueError('本检查器只校验根 type 为 "object" 的扁平分诊对象')
    if "additionalProperties" in schema:
        if schema["additionalProperties"] is not False:
            raise ValueError("additionalProperties 只支持 false：契约外字段必须报错")

    required = schema.get("required", [])
    if not isinstance(required, list) or not all(
            isinstance(field, str) for field in required):
        raise ValueError("required 应为字符串列表")

    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        raise ValueError("properties 应为对象")
    for field, prop_schema in properties.items():
        if not isinstance(prop_schema, dict):
            raise ValueError(f"字段 {field} 的子 Schema 应为对象")
        for key in sorted(prop_schema):
            if key not in _PROPERTY_SCHEMA_KEYWORDS:
                raise ValueError(
                    f"字段 {field} 的子 Schema 不支持关键字 {key!r}："
                    "本检查器只支持 type(string|boolean) 与 enum，"
                    "不处理嵌套 object/array 或其他约束"
                )
        prop_type = prop_schema.get("type")
        if prop_type not in _PROPERTY_TYPES:
            raise ValueError(
                f"字段 {field} 的 type 只支持 string/boolean，实际为 {prop_type!r}"
            )
        if "enum" in prop_schema and not isinstance(prop_schema["enum"], list):
            raise ValueError(f"字段 {field} 的 enum 应为列表")

    return properties


def validate_against_schema(data, schema):
    """按支持子集校验 data，返回问题列表；空列表表示结构合规。

    两步走：
    1. 先 _require_flat_object_schema(schema) 验证规则本身的形状，
       超出本章扁平分诊对象一律 ValueError（与数据无关，绝不静默放过）；
    2. 再用它检查数据，报告：顶层不是对象 / 缺必填字段 / 契约外字段 /
       字段类型不符 / 取值不在 enum 内。
    """
    properties = _require_flat_object_schema(schema)

    if not isinstance(data, dict):
        # 合法 JSON 但不是对象（[]、null、42、"..."）会走到这里：
        # 这是结构层的问题，不是解析层的问题（三层判定见 classify_output）
        return [f"顶层类型应为 object，实际为 {type(data).__name__}"]

    problems = []
    for field in schema.get("required", []):
        if field not in data:
            problems.append(f"缺少必填字段：{field}")

    if schema.get("additionalProperties") is False:
        for field in data:
            if field not in properties:
                problems.append(f"出现契约外字段：{field}")

    for field, value in data.items():
        prop_schema = properties.get(field)
        if prop_schema is None:
            continue
        prop_type = prop_schema["type"]
        # bool 是 int 的子类，但 str/bool/dict 互不为子类，直接判断即可
        if not isinstance(value, _PROPERTY_TYPES[prop_type]):
            problems.append(
                f"字段 {field} 类型应为 {prop_type}，实际为 {type(value).__name__}"
            )
            continue
        allowed = prop_schema.get("enum")
        if allowed is not None and value not in allowed:
            problems.append(f"字段 {field} 取值不在 enum 内：{value!r}")

    return problems


def contract_problems(data):
    """第 03 章任务书中的跨字段契约规则（机械可判定部分）。

    与第 03 章 prompt_testing.contract_problems 规则一致：
    needs_human 双向依赖、invalid 固定输出、summary 长度上限。
    调用前应已通过 Schema 校验；这里仍做类型防御，避免演示崩溃。
    """
    problems = []
    category = data.get("category")
    urgency = data.get("urgency")
    summary = data.get("summary")
    needs_human = data.get("needs_human")

    if isinstance(summary, str) and len(summary) > SUMMARY_MAX:
        problems.append(f"summary 超过 {SUMMARY_MAX} 字（实际 {len(summary)} 字）")

    high_risk = category == "complaint" or urgency == "high"
    if isinstance(needs_human, bool):
        if high_risk and needs_human is not True:
            problems.append("违反依赖规则：complaint 或 high 时 needs_human 必须为 true")
        if not high_risk and needs_human is not False:
            problems.append("违反依赖规则：非 complaint 且非 high 时 needs_human 必须为 false")

    if category == "invalid":
        if urgency != "low":
            problems.append("invalid 工单必须 urgency=low")
        if needs_human is not False:
            problems.append("invalid 工单必须 needs_human=false")
        if isinstance(summary, str) and summary not in INVALID_SUMMARIES:
            problems.append('invalid 工单 summary 只允许"输入为空"或"输入超过长度上限"')

    return problems


def classify_output(raw):
    """三层判定：返回 (layer, problems)。

    layer 取值：
    - "ok"：可解析、结构合规、契约合规；
    - "parse_error"：JSON 文本本身非法（被截断、混入其他文本、不是 JSON）；
    - "schema_mismatch"：能解析但不满足 Schema——包括"合法 JSON 但不是对象"
      （[]、null、42、"hello" 都是合法 JSON，它们违反的是顶层 type 约束，
      属于结构层，不属于解析层）以及缺字段/多字段/类型/枚举；
    - "contract_mismatch"：结构合规但违反跨字段契约规则。

    三层的检测依据不同：解析层看 json.loads 是否报错，结构层看 Schema，
    契约层看程序规则。把它们混成一层，就会把"格式对了但内容不对"
    误判成"没收到有效响应"。

    注意：layer 为 "ok" 只表示机械检查通过，不表示分类语义正确；
    语义正确性要靠第 03 章的固定样例与人工评审。
    """
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return "parse_error", ["输出不是合法 JSON（可能被截断或混入其他文本）"]

    # 顶层类型是否为 object 交给校验器判断，保证"结构合规"只有一份规则源
    schema_problems = validate_against_schema(data, TRIAGE_SCHEMA)
    if schema_problems:
        return "schema_mismatch", schema_problems

    problems = contract_problems(data)
    if problems:
        return "contract_mismatch", problems
    return "ok", []


# ---------------------------------------------------------------------------
# 非流式响应提取
# ---------------------------------------------------------------------------

def extract_openai_completion(payload):
    """从 OpenAI Chat Completions 风格的响应对象提取可见文本。

    返回 (text, info)。text 为 None 表示无法提取；info 始终包含：
    - problems：结构问题列表；
    - finish_reason / truncated / usage；
    - reasoning：单独返回的推理文本（如百炼思考模式的 reasoning_content），
      不并入 text——推理内容与可见回答的区分见第 02.5 节；
    - tool_calls：工具请求列表（处理归第 05 章），此时 content 可为 null。
    """
    info = {
        "problems": [],
        "finish_reason": None,
        "truncated": False,
        "usage": None,
        "reasoning": None,
        "tool_calls": None,
    }
    if not isinstance(payload, dict):
        info["problems"].append("响应不是 JSON 对象")
        return None, info

    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        info["problems"].append("响应缺少非空 choices 列表")
        return None, info

    choice = choices[0]
    if not isinstance(choice, dict):
        info["problems"].append("choices[0] 不是对象")
        return None, info

    info["finish_reason"] = choice.get("finish_reason")
    info["truncated"] = info["finish_reason"] == "length"
    if isinstance(payload.get("usage"), dict):
        info["usage"] = payload["usage"]

    message = choice.get("message")
    if not isinstance(message, dict):
        info["problems"].append("choices[0].message 不是对象")
        return None, info

    if isinstance(message.get("reasoning_content"), str):
        info["reasoning"] = message["reasoning_content"]

    if isinstance(message.get("tool_calls"), list):
        info["tool_calls"] = message["tool_calls"]

    content = message.get("content")
    if content is None:
        if info["tool_calls"] is not None:
            info["problems"].append("content 为 null 且携带工具请求：先处理工具调用（第 05 章）")
        else:
            info["problems"].append("content 为 null 且没有工具请求")
        return None, info
    if not isinstance(content, str):
        info["problems"].append(f"content 应为字符串，实际为 {type(content).__name__}")
        return None, info
    return content, info


def extract_anthropic_message(payload):
    """从 Anthropic Messages 风格的响应对象提取可见文本。

    返回 (text, info)。content 是块数组：只拼接 type=="text" 的块；
    thinking 块单独计数（不并入 text，见第 02.5 节）；
    stop_reason 为 max_tokens 视为截断，为 refusal 视为拒答。
    """
    info = {
        "problems": [],
        "stop_reason": None,
        "truncated": False,
        "refused": False,
        "usage": None,
        "thinking_blocks": 0,
        "tool_use_blocks": 0,
    }
    if not isinstance(payload, dict):
        info["problems"].append("响应不是 JSON 对象")
        return None, info

    info["stop_reason"] = payload.get("stop_reason")
    info["truncated"] = info["stop_reason"] == "max_tokens"
    info["refused"] = info["stop_reason"] == "refusal"
    if isinstance(payload.get("usage"), dict):
        info["usage"] = payload["usage"]

    content = payload.get("content")
    if not isinstance(content, list):
        info["problems"].append("content 应为块数组")
        return None, info

    parts = []
    for block in content:
        if not isinstance(block, dict):
            info["problems"].append("content 中存在非对象块")
            return None, info
        block_type = block.get("type")
        if block_type == "text":
            text = block.get("text")
            if not isinstance(text, str):
                info["problems"].append("text 块的 text 字段不是字符串")
                return None, info
            parts.append(text)
        elif block_type == "thinking":
            info["thinking_blocks"] += 1
        elif block_type == "tool_use":
            info["tool_use_blocks"] += 1
        else:
            info["problems"].append(f"未处理的块类型：{block_type!r}")

    if info["tool_use_blocks"]:
        info["problems"].append("响应携带工具请求：处理归第 05 章")
    return "".join(parts), info


# ---------------------------------------------------------------------------
# 流式解析：字节块 → 事件 → 文本
# ---------------------------------------------------------------------------

def _split_sse_field(line):
    """按 SSE 规则拆一行，返回 (字段名, 值)。

    - 以冒号开头的行是注释，返回 (None, None) 忽略；
    - 只有**第一个**冒号是分隔符；冒号后如果恰好有一个空格，只去掉这一个
      空格，其余字符原样保留（`data:  hello  ` 的值是 " hello  "，
      不是 "hello"——数据里的空格可能是内容的一部分）；
    - 整行没有冒号时，整行是字段名，值为空字符串。
    """
    if line.startswith(":"):
        return None, None
    name, separator, value = line.partition(":")
    if not separator:
        return line, ""
    if value.startswith(" "):
        value = value[1:]
    return name, value


class _SseParser:
    """WHATWG SSE 解析算法的教学子集：一个逐字符的行状态机。

    与"按空行 split"的写法相比，这里刻意解决了三件事：

    1. 行结束符可以是 LF、CRLF 或 CR。CRLF 可能**跨字节块**出现，
       所以读到 CR 时先挂起（pending_cr），下一个字符是 LF 就并成一个
       行结束符；又是 CR（或到了流末尾/普通字符）就按独立行结束符处理。
    2. 只有在空行处才派发事件。流结束时还挂在缓冲区里的内容
       **不伪造事件**，只标记 incomplete——连接断在半路时，
       "data: [DONE]" 只差一个换行并不代表真的收到了终止标记。
    3. 字段值不做 strip，冒号后只去掉一个可选空格。

    明确不实现（输入边界，见模块 docstring）：id:/retry: 的重连语义、
    注释行的其他用途、UTF-8 BOM 去除、Last-Event-ID 续传。
    """

    __slots__ = ("events", "line", "pending_cr", "event_name", "data_lines")

    def __init__(self):
        self.events = []        # 已派发的事件：{"event": 名称或 None, "data": 文本}
        self.line = ""          # 当前行已读到的字符（尚未遇到行结束符）
        self.pending_cr = False  # 上一个字符是 CR，等下一个字符确认是否为 CRLF
        self.event_name = None   # 当前事件累积的 event 字段
        self.data_lines = []      # 当前事件累积的 data 行（派发时用换行拼接）

    def feed_text(self, text):
        """喂入一段已解码的文本；可以以任意位置切断。"""
        for char in text:
            if self.pending_cr:
                self.pending_cr = False
                if char == "\n":
                    continue  # CRLF 算一个行结束符：行已在前一个 CR 处结束
            if char in ("\r", "\n"):
                if char == "\r":
                    self.pending_cr = True
                self._end_line()
                continue
            self.line += char

    def _end_line(self):
        """收到行结束符：处理 self.line 里累积的这一行。"""
        line, self.line = self.line, ""
        if line == "":
            self._dispatch()  # 空行 = 事件结束，这是唯一派发事件的时机
            return
        name, value = _split_sse_field(line)
        if name == "data":
            self.data_lines.append(value)
        elif name == "event":
            self.event_name = value
        # id / retry / 注释 / 其他字段：不改变事件内容，本示例跳过

    def _dispatch(self):
        """按规范派发：data 缓冲区为空则不产生事件，只重置状态。"""
        if self.data_lines:
            self.events.append({
                "event": self.event_name,
                "data": "\n".join(self.data_lines),
            })
        self.event_name = None
        self.data_lines = []

    def has_pending_content(self):
        """True 表示流结束时仍有未终止的行或未派发的半事件。"""
        return bool(self.line) or bool(self.data_lines) or self.event_name is not None


def parse_sse_stream(byte_chunks):
    """把任意切分的 UTF-8 字节块还原为 SSE 事件列表。

    输入前提：byte_chunks 是可迭代对象，逐项给出 bytes；切分位置任意，
    可以落在多字节字符、JSON 字符串、甚至 CRLF 的中间。返回 (events, incomplete)：

    - events：[{"event": 事件名或 None, "data": data 字段文本}]，
      **只包含已被空行终止的完整事件**；未收尾的残片不会出现在这里；
      同一事件的多个 data 行按 SSE 规范用换行拼接；
    - incomplete：True 表示流结束时仍有未收尾的字节（切进多字节字符）
      或未终止的行/事件（连接中断）。已产出的事件仍然可用，
      但调用方不能把它当成一次完整响应——完成门槛见
      openai_stream_ready / anthropic_stream_ready。

    本函数只做"还原完整事件"，不解析 data 里的 JSON。
    """
    decoder = codecs.getincrementaldecoder("utf-8")()
    parser = _SseParser()
    incomplete = False

    for chunk in byte_chunks:
        parser.feed_text(decoder.decode(chunk))
    try:
        parser.feed_text(decoder.decode(b"", final=True))
    except UnicodeDecodeError:
        # 流尾是半个多字节字符：这部分内容到底是不是完整字符，无法证明
        incomplete = True

    if parser.has_pending_content():
        incomplete = True
    return parser.events, incomplete


def assemble_openai_stream(events):
    """拼装 OpenAI 兼容风格的增量事件。返回 (text, info)。

    info：done（是否收到 [DONE]）、finish_reason、truncated、usage、
    problems（解析/协议问题列表）。增量片段可以是任意文本切分，
    包括把一个 JSON 对象切成多段——只有拼装完成后才能解析。

    明确的行为边界（都是"不能静默丢错"的要求）：
    - data 不是合法 JSON、或解析出来不是对象（null、[]、42…）→ 记入 problems；
    - 事件顶层带 error 对象 → 记入 problems；这是错误分支，
      不能因为后面又来了 [DONE] 就当成功；
    - 只处理候选 0：choices 里出现 index!=0 说明请求是 n>1 的多候选，
      它们是**不同的答案**，不是同一段的续写，绝不拼接；
    - 收到 [DONE] 之后的任何数据都不再追加进文本或 usage
      （终止标记后再收数据，说明流本身不可信）。
    """
    info = {
        "problems": [],
        "done": False,
        "finish_reason": None,
        "truncated": False,
        "usage": None,
    }
    parts = []
    extra_candidates = set()

    for event in events:
        data = event["data"]
        if info["done"]:
            # [DONE] 之后的数据一律不采信，也不追加
            info["problems"].append("收到 [DONE] 之后仍有数据事件：已忽略")
            continue
        if data == "[DONE]":
            info["done"] = True
            continue
        try:
            payload = json.loads(data)
        except ValueError:
            info["problems"].append(f"data 不是合法 JSON：{data[:40]!r}")
            continue
        if not isinstance(payload, dict):
            info["problems"].append(
                f"事件 payload 应为对象，实际为 {type(payload).__name__}：{data[:40]!r}"
            )
            continue
        if payload.get("error") is not None:
            # 错误分支：保留已收到的文本，但这次响应不能算成功
            info["problems"].append(f"流中出现 error 事件：{payload['error']!r}")
            continue
        if isinstance(payload.get("usage"), dict):
            info["usage"] = payload["usage"]
        choices = payload.get("choices")
        if not isinstance(choices, list):
            continue
        for choice in choices:
            if not isinstance(choice, dict):
                info["problems"].append("choices 中存在非对象候选：已忽略")
                continue
            index = choice.get("index", 0)  # 缺 index 时按候选 0 处理
            if index != 0:
                extra_candidates.add(repr(index))
                continue
            if choice.get("finish_reason") is not None:
                info["finish_reason"] = choice["finish_reason"]
                info["truncated"] = info["finish_reason"] == "length"
            delta = choice.get("delta")
            if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                parts.append(delta["content"])

    if extra_candidates:
        info["problems"].append(
            "出现候选 index=" + ", ".join(sorted(extra_candidates))
            + "：本示例只支持 n=1，多候选是不同答案，不拼接"
        )
    return "".join(parts), info


def assemble_anthropic_stream(events):
    """拼装 Anthropic 风格的事件流。返回 (text, info)。

    info：started / stopped（message_start / message_stop 是否出现）、
    stop_reason、truncated、usage（input_tokens 来自 message_start，
    output_tokens 来自 message_delta）、problems。
    text_delta 增量拼接为文本；input_json_delta（工具请求的 JSON 片段）
    只登记不解析——单个片段不是合法 JSON，处理归第 05 章。
    **message_stop 之后的任何事件都不再采信**：不追加文本，不改
    stop_reason/truncated，也不覆盖 usage，并各记一条 problem——
    否则一条尾随的 message_delta 就能把截断或拒答"洗"成 end_turn。
    payload 不是对象或出现 error 事件都记入 problems，不静默丢弃。
    """
    info = {
        "problems": [],
        "started": False,
        "stopped": False,
        "stop_reason": None,
        "truncated": False,
        "usage": {},
        "partial_tool_json_blocks": 0,
    }
    parts = []
    for event in events:
        if info["stopped"]:
            # 统一入口：消息已结束后，任何后续事件都不能改写文本、结束原因或用量
            info["problems"].append(
                f"message_stop 之后仍有事件（{event.get('event')!r}）：已忽略，"
                "不改变文本、结束原因与用量"
            )
            continue
        try:
            payload = json.loads(event["data"])
        except ValueError:
            info["problems"].append(f"data 不是合法 JSON：{event['data'][:40]!r}")
            continue
        if not isinstance(payload, dict):
            info["problems"].append(
                f"事件 payload 应为对象，实际为 {type(payload).__name__}："
                f"{event['data'][:40]!r}"
            )
            continue
        event_type = payload.get("type")
        if event_type == "message_start":
            info["started"] = True
            message = payload.get("message")
            if isinstance(message, dict) and isinstance(message.get("usage"), dict):
                usage = message["usage"]
                if "input_tokens" in usage:
                    info["usage"]["input_tokens"] = usage["input_tokens"]
        elif event_type == "content_block_delta":
            delta = payload.get("delta")
            if not isinstance(delta, dict):
                info["problems"].append("content_block_delta 缺少 delta 对象")
                continue
            if delta.get("type") == "text_delta" and isinstance(delta.get("text"), str):
                parts.append(delta["text"])
            elif delta.get("type") == "input_json_delta":
                info["partial_tool_json_blocks"] += 1
        elif event_type == "message_delta":
            delta = payload.get("delta")
            if isinstance(delta, dict) and delta.get("stop_reason") is not None:
                info["stop_reason"] = delta["stop_reason"]
                info["truncated"] = info["stop_reason"] == "max_tokens"
            usage = payload.get("usage")
            if isinstance(usage, dict) and "output_tokens" in usage:
                info["usage"]["output_tokens"] = usage["output_tokens"]
        elif event_type == "message_stop":
            info["stopped"] = True
        elif event_type == "ping":
            pass
        elif event_type == "error":
            info["problems"].append(f"流中出现 error 事件：{payload.get('error')!r}")
        # content_block_start / content_block_stop 等事件本示例不需要额外处理
    return "".join(parts), info


# ---------------------------------------------------------------------------
# 流式完成门槛：什么情况下才可以把拼装文本当成一次完整回答
# ---------------------------------------------------------------------------

def openai_stream_ready(info, incomplete):
    """OpenAI 风格流式结果的完成门槛。返回 (accepted, blocking_problems)。

    四个条件缺一不可：
    1. incomplete 为 False：事件流没有残片（连接没断在半路）；
    2. info["done"] 为 True：收到了 [DONE] 终止标记；
    3. info["finish_reason"] == "stop"：结束原因允许判定为"回答已完成"。
       length（被输出上限切断）、tool_calls（等工具结果）、content_filter
       或 None（还没收到结束原因）都不算完成；
    4. info["problems"] 为空：没有解析/协议问题（含 error 事件、多候选）。

    门槛通过后才值得做三层判定；文本"碰巧能解析成合法 JSON"不能替代
    这四条——工具请求、拒答、截断都可能凑出一段能解析的文本。
    """
    problems = []
    if incomplete:
        problems.append("事件流存在未终止的残片：连接中断，不能当成完整响应")
    if not info.get("done"):
        problems.append("未收到 [DONE] 终止标记：流尚未结束")
    finish_reason = info.get("finish_reason")
    if finish_reason != "stop":
        problems.append(
            f"结束原因为 {finish_reason!r}，不是 stop：不能判定分诊已完成"
            "（length=截断，tool_calls=等工具结果，None=未收到结束原因）"
        )
    problems.extend(info.get("problems", []))
    return not problems, problems


def anthropic_stream_ready(info, incomplete):
    """Anthropic 风格流式结果的完成门槛。返回 (accepted, blocking_problems)。

    四个条件：
    1. incomplete 为 False；
    2. info["stopped"] 为 True：收到了 message_stop；
    3. info["stop_reason"] == "end_turn"：模型自然结束。
       max_tokens（截断）、refusal（拒答）、tool_use（等工具结果）都不算完成；
    4. info["problems"] 为空。
    """
    problems = []
    if incomplete:
        problems.append("事件流存在未终止的残片：连接中断，不能当成完整响应")
    if not info.get("stopped"):
        problems.append("未收到 message_stop 事件：流尚未结束")
    stop_reason = info.get("stop_reason")
    if stop_reason != "end_turn":
        problems.append(
            f"stop_reason 为 {stop_reason!r}，不是 end_turn：不能判定分诊已完成"
            "（max_tokens=截断，refusal=拒答，tool_use=等工具结果）"
        )
    problems.extend(info.get("problems", []))
    return not problems, problems


# ---------------------------------------------------------------------------
# 接口错误分类与重试判定（教学版）
# ---------------------------------------------------------------------------

# 状态码只能给出**初步**分类：429 具体是什么原因，必须读错误体才知道，
# 所以 429 不在这张表里，单独走 _classify_429。
HTTP_ERROR_KINDS = {
    400: "invalid_request",
    401: "invalid_api_key",
    403: "access_denied",
    404: "not_found",
    413: "request_too_large",
}

# 429 错误体里的原因线索（虚构样本用；字段名以各家错误码页为准）。
# 判定顺序**先额度后限速**：Anthropic 的消费上限与真正的限速共用
# error.type=="rate_limit_error"，只靠类型名分会把"退避也没用"的那类放行。
#   Anthropic 消费上限的判别字段：error.details.error_code
#     = "enforced_spend_limit_reached"
#   OpenAI 错误码页的额度/余额类：credit_balance_exhausted、
#     organization_spend_limit_exceeded、project_spend_limit_exceeded、
#     organization_usage_limit_exceeded、insufficient_quota
#   百炼：Throttling.AllocationQuota、Arrearage
_QUOTA_HINTS = ("insufficient_quota", "allocationquota", "arrearage",
                "billing", "spend_limit", "usage_limit",
                "credit_balance_exhausted", "balance_depleted",
                "enforced_spend_limit_reached")
_RATE_LIMIT_HINTS = ("rate_limit", "ratelimit", "ratequota", "throttling",
                     "slow_down")


def _error_body_strings(body):
    """从各家风格的错误体里取出可能的错误码/类型字符串（不猜测其他嵌套结构）。

    覆盖：顶层 code/type/error_code；error.code / error.type；
    以及 Anthropic 用来区分消费上限的 error.details.error_code。
    """
    strings = []
    if not isinstance(body, dict):
        return strings
    for key in ("code", "type", "error_code"):
        value = body.get(key)
        if isinstance(value, str):
            strings.append(value)
    error = body.get("error")
    if isinstance(error, dict):
        for key in ("code", "type"):
            value = error.get(key)
            if isinstance(value, str):
                strings.append(value)
        details = error.get("details")
        if isinstance(details, dict):
            value = details.get("error_code")
            if isinstance(value, str):
                strings.append(value)
    elif isinstance(error, str):
        strings.append(error)
    return strings


def _classify_429(body):
    """429 的第二步：读错误体区分暂时限速、额度/余额不足与未知原因。

    覆盖三种风格：OpenAI 的 error.code（如 insufficient_quota、
    credit_balance_exhausted）、Anthropic 的 error.type +
    error.details.error_code（消费上限与限速同用 rate_limit_error，
    靠 details.error_code=="enforced_spend_limit_reached" 区分），
    以及百炼原生的顶层 code（如 Throttling.AllocationQuota、Arrearage）。
    **具体额度原因优先于笼统的限速类型**；读不出来就返回 "unknown"——
    把未知 429 一律当限流去退避，余额耗尽的场景会一直重试到失败到底。
    """
    texts = [text.lower() for text in _error_body_strings(body)]
    for lowered in texts:
        if any(hint in lowered for hint in _QUOTA_HINTS):
            return "quota_exceeded"
    for lowered in texts:
        if any(hint in lowered for hint in _RATE_LIMIT_HINTS):
            return "rate_limited"
    return "unknown"


def classify_http_error(status, body=None):
    """把 HTTP 状态码**与错误体**一起归为教学用的错误类别。

    类别集合：invalid_request、invalid_api_key、access_denied、not_found、
    request_too_large、rate_limited、quota_exceeded、server_error（5xx）、
    unknown。

    规则：
    - 429 必须读错误体才知道原因（_classify_429）：
      error.code=="insufficient_quota"/"credit_balance_exhausted"/
      "organization_spend_limit_exceeded" 等、code 含 "Throttling.AllocationQuota"/
      "Arrearage"、或 Anthropic 的 error.details.error_code==
      "enforced_spend_limit_reached" → quota_exceeded；error code/type 含
      "rate_limit"/"slow_down"/"Throttling.RateQuota" → rate_limited；
      额度类**优先于**限速类判定（两者可能同时出现在一个错误体里）；
      判不出来 → unknown；
    - 其他状态码按 HTTP_ERROR_KINDS 映射；5xx 统一 server_error；
      映射表没有的状态码 → unknown。
    """
    if status == 429:
        return _classify_429(body)
    if status in HTTP_ERROR_KINDS:
        return HTTP_ERROR_KINDS[status]
    if 500 <= status <= 599:
        return "server_error"
    return "unknown"


def should_retry(error_kind, side_effects=False):
    """按"错误原因 + 请求是否已产生副作用"决定是否重试。

    返回 (retry, reason)。error_kind 来自 classify_http_error(status, body)，
    或手工给出 "timeout" / "network_error"。

    规则（与第 05.4 节工具层一致，这里作用于模型接口层）：
    - 请求被明确拒绝（400/401/403/404/413）：没有执行，重试也不会变成功，
      先修正请求或凭据；
    - rate_limited（已确认是暂时限速的 429）：请求未被处理，
      可**有限**退避重试；
    - quota_exceeded（额度/余额不足，同样是 429）：退避不能解决，
      先修复余额或额度再请求——OpenAI 错误码指引就是把 insufficient_quota
      归为需要账号侧修复、而非重试的一类；
    - 5xx / 超时 / 网络错误：**不能证明未执行**。只读请求可以
      有限重试；有副作用的请求必须先确认状态或依赖幂等保障，不自动重试；
    - unknown：保守不重试，先读错误码/错误体把原因确定下来。

    边界：这里的"可重试"只指**本次模型请求**。重试本次请求不等于整个流程
    可以重跑——如果这次调用之后已经写过工单、发过消息、扣过费，
    重跑整条流程会产生第二次副作用。下游副作用边界仍按第 05.4 节处理。
    """
    if error_kind in {"invalid_request", "invalid_api_key", "access_denied",
                      "not_found", "request_too_large"}:
        return False, "请求被明确拒绝：先修正请求或凭据，重试不会改变结果"
    if error_kind == "rate_limited":
        return True, "已确认是暂时限速：请求未被处理，按服务端建议退避后有限重试"
    if error_kind == "quota_exceeded":
        return False, ("额度/余额不足（同为 429）：退避不能解决，"
                       "先修复余额或额度再请求")
    if error_kind in {"server_error", "timeout", "network_error"}:
        if side_effects:
            return False, "结果状态不明且请求有副作用：先确认状态或依赖幂等，再决定"
        return True, "只读请求状态不明：可有限次重试，并记录每次尝试"
    if error_kind == "unknown":
        return False, ("原因未定：先读错误体的 code/type 确定是限速还是额度，"
                       "未确认前不自动重试")
    return False, f"未知错误类别：{error_kind!r}，先人工判断"
