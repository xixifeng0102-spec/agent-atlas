"""第 06 章教学示例：受控 Agent 循环的机制层。

默认离线：模型入口是一个可替换的替身（见 agent_loop_samples.py），
工具执行、参数校验、预算记账与停止判断都由本文件中的真实 Python 代码完成。
本文件不发送任何网络请求，不调用任何模型，不读取任何凭据。

支持的子集与已知限制（正文 06.3／06.5 逐条对应）：

* 消息格式沿用第 05 章：``assistant`` 消息里的 ``tool_calls`` 是请求列表，
  ``tool`` 消息用 ``tool_call_id`` 指回请求；一轮可以返回多个请求，
  但单轮请求数超过 ``LOOP_LIMITS["max_calls_per_turn"]`` 时，超出的请求
  会明确拒绝并回传结果，不静默丢弃。
* 参数声明只支持"对象 + 字符串字段 + 可选正则与长度上限"这一子集；
  超出子集的声明在建表时直接报错，不静默放行。
* 预算按"先检查、后执行、执行过才记账"的顺序生效；被预算挡下的请求
  不会产生任何工具调用次数，也不会被算进消耗。
* ``wall_clock_seconds`` 是**时长**：循环入口把起点绑定到传入的时钟读数上，
  因此起点不为 0 的时钟不会被当成"已经超时"。
* 工具执行、结果契约校验与安全序列化处在同一个受控边界里：坏回执
  （缺 ``error``、未登记错误码、不可 JSON 编码）一律转成该请求的
  ``TOOL_FAILED``，不会让循环崩溃，也不会留下悬空请求。
* 写操作的作用清单区分两种状态：**已确认**（拿到 ``ok`` 回执）与
  **结果未知**（发起过但异常或回执不合格）。失败不等于没写。
* 重复额度（``max_repeated_calls``）只放松读工具；写请求无论有无额度
  都不重放。
* 最后一条响应也要过接纳策略：取消或截止已过时，文本保留供检查，
  但不报"正常完成"（见 06.5）。
* 取消与截止时间是**协作式检查**，只发生在检查点。已经开始运行的
  函数无法被一个标志打断（见 06.5），其已产生的作用也不会被撤销。
* 不做并发、不做重试、不做持久化恢复、不做权限体系：
  分别归第 27、14、24 章；任务级规划与反思归第 08 章。
"""

import copy
import json
import re
import sys


# --------------------------------------------------------------------------
# 一、错误与停止原因：一份清单，正文与测试都引用它
# --------------------------------------------------------------------------

# 工具结果层错误码：沿用第 05 章的语义与命名，新增的都是循环层原因。
RESULT_ERROR_CODES = (
    "UNKNOWN_TOOL",          # 名称不在允许表中（05.4）
    "INVALID_ARGUMENTS",     # 参数不符合契约，未执行（05.3）
    "NOT_FOUND",             # 合法查询的业务结果（05.4）
    "TOOL_FAILED",           # 工具内部异常，不回传堆栈（05.4）
    "BUDGET_EXCEEDED",       # 循环层：预算不允许执行
    "NOT_EXECUTED_CANCELLED",  # 循环层：取消检查点之后的请求
    "NOT_EXECUTED_DEADLINE",   # 循环层：截止时间已过之后的请求
    "NOT_EXECUTED_NO_PROGRESS",  # 循环层：重复且无新证据的请求
    "NOT_EXECUTED_DUPLICATE_WRITE",  # 循环层：写操作不重复执行
)

# 循环停止原因：正常完成只有一种，其余都是"没做完就停了"。
STOP_REASONS = (
    "final_answer",            # 模型给出文本回答且没有新的工具请求
    "max_model_calls",         # 模型调用次数预算耗尽
    "max_tool_calls",          # 工具执行次数预算耗尽
    "max_steps",               # 回合数（轮次）预算耗尽
    "max_tokens",              # token 预算耗尽
    "wall_clock_deadline",     # 截止时间已过
    "cancelled",               # 外部取消
    "repeated_no_progress",    # 重复请求且没有新证据
    "model_output_invalid",    # 模型返回无法判定为请求或回答
    "protocol_error",          # 请求批结构损坏，无法可靠对应结果
    "usage_unknown",           # 缺少用量，无法在不撒谎的前提下继续记 token
)

# 停止原因 → 未执行请求的结果码：拒绝也必须回传，不能让请求悬空。
_REFUSAL_CODES = {
    "cancelled": "NOT_EXECUTED_CANCELLED",
    "wall_clock_deadline": "NOT_EXECUTED_DEADLINE",
    "repeated_no_progress": "NOT_EXECUTED_NO_PROGRESS",
    "max_tool_calls": "BUDGET_EXCEEDED",
    "max_tokens": "BUDGET_EXCEEDED",
    "max_model_calls": "BUDGET_EXCEEDED",
    "max_steps": "BUDGET_EXCEEDED",
    "usage_unknown": "BUDGET_EXCEEDED",
}

# 单轮请求数上限与各类循环上限：正文 06.3 的"边界"一节直接引用这里。
LOOP_LIMITS = {
    "max_calls_per_turn": 4,
    "max_messages": 200,
}


class ProtocolError(ValueError):
    """消息结构没有满足约定，无法安全建立请求与结果的对应关系。"""


class ModelOutputError(ValueError):
    """模型返回既不是可判定的工具请求，也不是有效的文本回答。"""


class Cancelled(Exception):
    """取消令牌在某个检查点被观察到已取消。"""


class UnsupportedSchema(ValueError):
    """工具参数声明超出本示例支持的子集。"""


class ToolContractError(ValueError):
    """工具回执不合格：结构不对，或内容无法安全编码成 JSON。"""


def json_safe(value):
    """能否原样写进 ``tool`` 消息：与 ``_tool_message`` 用同一组参数。"""
    try:
        json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        return False
    return True


def check_tool_result(result):
    """工具回执的完整契约：布尔 ``ok`` + 成功必须有 ``data`` 字段 + 可序列化内容。

    这一步存在的理由是"执行了"与"拿到了可用回执"是两件事：返回
    ``{"ok": false}`` 而没有 error 对象、成功信封里根本没有 ``data`` 字段、
    或成功数据里装着集合与 NaN，都只是这一次执行**没有产出可用结果**，
    不能让它变成循环的崩溃点，也不能悄悄写成空成功。

    ``data`` 只查**键在不在**，不查值真不真：``null``、``""``、``[]``、``{}``
    都是合法的成功数据。用 ``if not result.get("data")`` 会把显式空值误判成
    坏回执。信封结构与每个工具自己的数据形状是两层，本示例只检查前者。
    """
    if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
        raise ToolContractError("工具结果必须是带布尔 ok 的对象。")
    if result["ok"]:
        if "data" not in result:
            raise ToolContractError(
                "成功结果必须带 data 字段（值可以是 null、空串、空列表或空对象）。")
        if not json_safe(result):
            raise ToolContractError("成功结果里有无法安全序列化的内容。")
        return result
    error = result.get("error")
    if not isinstance(error, dict):
        raise ToolContractError("失败结果必须带 error 对象。")
    if error.get("code") not in RESULT_ERROR_CODES:
        raise ToolContractError(
            f"失败结果的错误码不在登记表中：{error.get('code')!r}。")
    message = error.get("message")
    if not isinstance(message, str) or not message.strip():
        raise ToolContractError("失败结果的 message 须为非空字符串。")
    if not json_safe(result):
        raise ToolContractError("失败结果里有无法安全序列化的内容。")
    return result


def ok_result(data):
    return {"ok": True, "data": data}


def error_result(code, message):
    if code not in RESULT_ERROR_CODES:
        raise ValueError(f"未登记的结果错误码：{code}")
    return {"ok": False, "error": {"code": code, "message": message}}


# --------------------------------------------------------------------------
# 二、时钟与取消：把"确定性测试"和"强制中止"区分开
# --------------------------------------------------------------------------


class ManualClock:
    """可手动推进的时钟，用于确定性演示与测试；不 sleep，不等待。"""

    def __init__(self, start=0.0):
        self._now = float(start)

    def now(self):
        return self._now

    def advance(self, seconds):
        # 真实工具"耗时"由被测代码自己推进时钟，因此测试里可以精确知道
        # 哪一次调用越过了截止时间，而不需要真的 sleep。
        self._now += float(seconds)
        return self._now


class SystemClock:
    """真实运行用的单调时钟；只能测量，不能加速。"""

    def __init__(self):
        import time

        self._time = time.monotonic
        self._origin = self._time()

    def now(self):
        return self._time() - self._origin


class CancelToken:
    """协作式取消：循环在检查点读取它，而不是打断正在运行的函数。"""

    def __init__(self):
        self._cancelled = False
        self._reason = None

    def cancel(self, reason="user"):
        self._cancelled = True
        self._reason = reason
        return self._cancelled

    def cancelled(self):
        return self._cancelled

    @property
    def reason(self):
        return self._reason

    def checkpoint(self, where):
        if self._cancelled:
            raise Cancelled(f"{where} 检查点：已取消（原因 {self._reason}）")


# --------------------------------------------------------------------------
# 三、预算：单位、记账时机与"用量缺失"的诚实处理
# --------------------------------------------------------------------------

USAGE_PROVIDER = "provider"   # 响应里带的 usage（本示例中是替身给出的合成数字）
USAGE_ESTIMATED = "estimated"  # 本地按字符粗估，只能看趋势，不能当账单
USAGE_MISSING = "missing"      # 没有用量：不能按 0 记账


class Budget:
    """循环级资源上限。

    六类单位各自独立，避免把"步数"和"token"混成一个数：

    * ``max_steps``：回合数。一个回合 = 一次模型调用 + 该回合内的工具执行。
    * ``max_model_calls`` / ``max_tool_calls``：两类调用次数。
    * ``max_total_tokens``：token 上限；来源见 ``token_source``。
    * ``wall_clock_seconds``：**时长**，起点在循环入口绑定当时的时钟读数
      （协作式检查，只挡后面的工作）。
    * ``max_repeated_calls``：允许几次"重复且无新证据"的**读**请求；
      写请求无论有没有额度都不重放。

    检查在执行**之前**，记账在执行**之后**：被挡下的请求既不消耗额度，
    也不会产生工具调用次数。
    """

    def __init__(self, max_steps=6, max_model_calls=6, max_tool_calls=8,
                 max_total_tokens=None, wall_clock_seconds=None,
                 max_repeated_calls=0, fail_on_usage_unknown=True):
        self.max_steps = max_steps
        self.max_model_calls = max_model_calls
        self.max_tool_calls = max_tool_calls
        self.max_total_tokens = max_total_tokens
        self.wall_clock_seconds = wall_clock_seconds
        self.max_repeated_calls = max_repeated_calls
        # token 上限存在时，缺少用量是"无法证明没超"，不是"没超"。
        self.fail_on_usage_unknown = (
            fail_on_usage_unknown and max_total_tokens is not None
        )
        self.steps = 0
        self.model_calls = 0
        self.tool_calls = 0
        self.tokens_total = 0
        self.tokens_from = {USAGE_PROVIDER: 0, USAGE_ESTIMATED: 0,
                            USAGE_MISSING: 0}
        self.repeated_calls = 0
        # 时长起点在循环入口绑定（run_loop 调用 bind_clock）；绑定之前
        # deadline 为 None，检查时按"首次使用即起点"处理，绝不当绝对时刻。
        self._clock_bound = False
        self.deadline = None

    def bind_clock(self, clock):
        """把 ``wall_clock_seconds`` 这个**时长**换算成绝对截止时刻。"""
        if self.wall_clock_seconds is None:
            self.deadline = None
        else:
            self.deadline = clock.now() + float(self.wall_clock_seconds)
        self._clock_bound = True
        return self.deadline

    def deadline_at(self, clock):
        if self.wall_clock_seconds is None:
            return None
        if not self._clock_bound:
            self.bind_clock(clock)
        return self.deadline

    # -- 只读检查：不改变任何计数 -------------------------------------------

    def check_model_call(self, clock):
        if self.model_calls >= self.max_model_calls:
            return "max_model_calls"
        if self.steps >= self.max_steps:
            return "max_steps"
        deadline = self.deadline_at(clock)
        if deadline is not None and clock.now() >= deadline:
            return "wall_clock_deadline"
        reason = self._check_tokens()
        if reason:
            return reason
        if self.fail_on_usage_unknown and self.usage_unknown:
            # 有一次调用没给出用量：继续记 token 就是假账，先停。
            return "usage_unknown"
        return None

    def check_tool_call(self, clock):
        if self.tool_calls >= self.max_tool_calls:
            return "max_tool_calls"
        deadline = self.deadline_at(clock)
        if deadline is not None and clock.now() >= deadline:
            return "wall_clock_deadline"
        reason = self._check_tokens()
        if reason:
            return reason
        if self.fail_on_usage_unknown and self.usage_unknown:
            # 上一次调用没给用量：本回合的工具执行同样无法证明在预算内。
            return "usage_unknown"
        return None

    def check_final_answer(self, clock):
        """最后一条响应的接纳检查：不检查"还能不能再发一次"。

        与 ``check_model_call`` 的区别是刻意的：回合数与模型次数上限回答的是
        "要不要再干活"，而这里要回答的是"这条已经拿到的文本能不能算完成"。
        用前者判最终答案，会把**恰好用完次数的合法完成**误判成预算耗尽。
        已声明的 token 软上限（一次调用打超）也不在这里追认成失败——
        那一次调用的用量已经落在事后记账里，撤不回；正文 06.5 把这条写在明面上。
        """
        deadline = self.deadline_at(clock)
        if deadline is not None and clock.now() >= deadline:
            return "wall_clock_deadline"
        if self.fail_on_usage_unknown and self.usage_unknown:
            return "usage_unknown"
        return None

    def _check_tokens(self):
        if self.max_total_tokens is None:
            return None
        if self.tokens_total >= self.max_total_tokens:
            return "max_tokens"
        return None

    # -- 记账：只在事情真的发生之后调用 ------------------------------------

    def charge_model_call(self, usage, source=USAGE_PROVIDER):
        """记一次模型调用；``usage`` 缺失时记为 unknown，不按 0 处理。"""
        self.model_calls += 1
        if source == USAGE_MISSING or not isinstance(usage, dict):
            self.tokens_from[USAGE_MISSING] += 1
            return
        tokens = usage.get("total_tokens")
        if not isinstance(tokens, int) or isinstance(tokens, bool) or tokens < 0:
            self.tokens_from[USAGE_MISSING] += 1
            return
        self.tokens_total += tokens
        self.tokens_from[source] += tokens

    def charge_tool_call(self):
        self.tool_calls += 1

    def charge_step(self):
        self.steps += 1

    def note_repeated_call(self):
        self.repeated_calls += 1

    @property
    def usage_unknown(self):
        return self.tokens_from[USAGE_MISSING] > 0

    def remaining(self):
        return {
            "steps": self.max_steps - self.steps,
            "model_calls": self.max_model_calls - self.model_calls,
            "tool_calls": self.max_tool_calls - self.tool_calls,
            "tokens": (
                None if self.max_total_tokens is None
                else self.max_total_tokens - self.tokens_total
            ),
            "deadline_at": self.deadline,  # 绝对时刻，不是"还剩几秒"
            "repeated_calls_left": (
                self.max_repeated_calls - self.repeated_calls
            ),
        }


def estimate_tokens(text):
    """粗估 token 数：按 UTF-8 字节数除以 4 向上取整。

    这不是任何供应商的分词结果，只用于观察"量级在涨"，
    不能当作账单、不能用于证明未超预算（见 06.5 的三种来源区分）。
    """
    if not isinstance(text, str):
        raise ValueError("只能估算字符串")
    return (len(text.encode("utf-8")) + 3) // 4


# --------------------------------------------------------------------------
# 四、工具声明与参数校验：定义与校验共用同一份规则
# --------------------------------------------------------------------------

_STRING_RULE_TYPES = ("string",)


def _require_string_rule(field_name, rule):
    """把字段声明限制在本示例支持的子集内，超集直接报错。"""
    if not isinstance(rule, dict):
        raise UnsupportedSchema(f"{field_name}：字段规则必须是对象。")
    unknown = set(rule) - {"type", "pattern", "max_length", "description"}
    if unknown:
        raise UnsupportedSchema(
            f"{field_name}：不支持的声明 {sorted(unknown)}；"
            "本示例只支持字符串字段的 type/pattern/max_length。"
        )
    if rule.get("type") not in _STRING_RULE_TYPES:
        raise UnsupportedSchema(f"{field_name}：本示例只支持 string 字段。")
    if "pattern" in rule:
        try:
            re.compile(rule["pattern"])
        except re.error as exc:
            raise UnsupportedSchema(f"{field_name}：正则无效（{exc}）") from None
    if "max_length" in rule and not isinstance(rule["max_length"], int):
        raise UnsupportedSchema(f"{field_name}：max_length 须为整数。")
    return rule


def build_tool_spec(name, description, fields, required=(), side_effects=False,
                    read_only=None):
    """由同一份字段规则生成"给模型的声明"和"执行端的校验"。"""
    rules = {k: _require_string_rule(k, v) for k, v in fields.items()}
    missing = set(required) - set(rules)
    if missing:
        raise UnsupportedSchema(f"{name}：required 中出现未声明字段 {sorted(missing)}")
    if read_only is None:
        read_only = not side_effects
    if read_only and side_effects:
        raise UnsupportedSchema(f"{name}：read_only 与 side_effects 不能同时为真。")
    schema = {
        "type": "object",
        "properties": {
            k: {kk: vv for kk, vv in v.items() if kk != "max_length"}
            for k, v in rules.items()
        },
        "required": list(required),
        "additionalProperties": False,
    }
    return {
        "name": name,
        "description": description,
        "schema": schema,
        "rules": rules,          # 执行端校验用，包含 max_length
        "side_effects": side_effects,
        "read_only": read_only,
    }


def tool_definitions(tool_specs):
    """发给模型的工具声明；与执行端校验同源，不需要在两处手抄。"""
    return [
        {"type": "function", "function": {
            "name": spec["name"],
            "description": spec["description"],
            "parameters": copy.deepcopy(spec["schema"]),
        }}
        for spec in tool_specs
    ]


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON 不允许重复字段。")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("不接受非标准 JSON 数值常量。")


def validate_arguments(spec, raw):
    """执行端参数校验：可解析 ≠ 字段正确 ≠ 业务允许。"""
    if not isinstance(raw, str) or len(raw) > 4096:
        raise ValueError("参数须为不超过 4096 字符的 JSON 字符串。")
    try:
        args = json.loads(raw, object_pairs_hook=unique_object,
                          parse_constant=reject_constant)
    except (ValueError, RecursionError):
        raise ValueError("参数必须为有效 JSON，不能重复字段。") from None
    if not isinstance(args, dict):
        raise ValueError("参数必须是 JSON 对象。")
    rules = spec["rules"]
    if set(args) - set(rules):
        raise ValueError(f"只接受这些字段：{sorted(rules)}。")
    for field in spec["schema"]["required"]:
        if field not in args:
            raise ValueError(f"缺少必填字段 {field}。")
    for field, value in args.items():
        rule = rules[field]
        if not isinstance(value, str):
            raise ValueError(f"{field} 必须是字符串。")
        if "pattern" in rule and not re.fullmatch(rule["pattern"], value):
            raise ValueError(f"{field} 必须符合 {rule['pattern']}。")
        if "max_length" in rule and len(value) > rule["max_length"]:
            raise ValueError(f"{field} 长度不得超过 {rule['max_length']}。")
    return args


def canonical_call_key(name, args):
    """用于判断"同一请求是否已经发过"的稳定键。"""
    return (name, json.dumps(args, ensure_ascii=False, sort_keys=True))


# --------------------------------------------------------------------------
# 五、模型返回的判定：请求、回答、还是什么都不是
# --------------------------------------------------------------------------

def normalize_assistant_turn(turn):
    """把模型返回规整成 ``{content, tool_calls, usage}`` 三件套。

    判定顺序刻意先查结构再查语义：既没有文本也没有工具请求的返回
    不能当成"沉默即成功"。"没有请求"有两种写法（字段缺失与空列表），
    在这里先归成一种，再统一要求非空白文本——否则 ``tool_calls: []``
    会绕过有效回答检查，把空文本判成完成。
    """
    if not isinstance(turn, dict):
        raise ModelOutputError(f"模型返回应为对象，实际为 {type(turn).__name__}。")
    if turn.get("role") != "assistant":
        raise ModelOutputError("模型返回缺少 role=assistant。")
    content = turn.get("content")
    if content is not None and not isinstance(content, str):
        raise ModelOutputError("content 非空时必须是字符串。")
    calls = turn.get("tool_calls")
    if calls is None:
        calls = []
    elif not isinstance(calls, list):
        raise ModelOutputError("tool_calls 必须是列表。")
    if not calls and not (isinstance(content, str) and content.strip()):
        raise ModelOutputError("既没有工具请求也没有有效文本回答。")
    usage = turn.get("usage")
    if usage is not None and not isinstance(usage, dict):
        raise ModelOutputError("usage 必须是对象或缺失。")
    return {"content": content, "tool_calls": calls, "usage": usage}


def check_call_batch(calls):
    """执行前先检查整批结构：ID 缺失或重复就整批停，不做部分执行。"""
    seen = set()
    for call in calls:
        if not isinstance(call, dict):
            raise ProtocolError("调用项必须是对象。")
        call_id = call.get("id")
        if not isinstance(call_id, str) or not call_id:
            raise ProtocolError("调用 ID 缺失。")
        if call_id in seen:
            raise ProtocolError(f"调用 ID 重复：{call_id}")
        seen.add(call_id)
        function = call.get("function")
        if call.get("type") != "function" or not isinstance(function, dict):
            raise ProtocolError("预期 function 类型调用。")
        if not isinstance(function.get("name"), str) or not function["name"]:
            raise ProtocolError("函数名称缺失。")
        if not isinstance(function.get("arguments"), str):
            raise ProtocolError("arguments 必须是 JSON 字符串。")


# --------------------------------------------------------------------------
# 五之二、工具注册表：声明、执行与调用计数共用一个对象
# --------------------------------------------------------------------------


class Toolkit:
    """把"给模型的声明""执行端校验""真实调用"钉在同一个实例上。

    ``calls`` 记录实际执行的每一次调用，测试用它断言"被预算挡下的请求
    确实一次都没执行"，而不是只断言程序打印了某句话。
    """

    def __init__(self, specs, handlers, initial_messages):
        names = [spec["name"] for spec in specs]
        if len(set(names)) != len(names):
            raise ValueError("工具声明中出现重名。")
        if set(names) != set(handlers):
            raise ValueError(
                f"声明与实现不一致：只声明 {sorted(names)}，"
                f"却提供 {sorted(handlers)}。"
            )
        self._specs = [copy.deepcopy(spec) for spec in specs]
        self._handlers = dict(handlers)
        self.initial_messages = copy.deepcopy(initial_messages)
        self.calls = []

    def tool_specs(self):
        return copy.deepcopy(self._specs)

    def spec_of(self, name):
        for spec in self._specs:
            if spec["name"] == name:
                return spec
        return None

    def invoke(self, name, args):
        """真正执行工具函数，并把回执过一遍完整契约。

        契约不合格在这里**抛出**而不是返回半成品：调用方（``run_loop``）
        把它和函数内部异常归成同一类处理——这一次执行没有产出可用结果，
        转成该请求的 ``TOOL_FAILED``。执行已经发生，所以计数照记。
        """
        self.calls.append((name, json.dumps(args, ensure_ascii=False, sort_keys=True)))
        return check_tool_result(self._handlers[name](**args))

    def count_of(self, name=None):
        if name is None:
            return len(self.calls)
        return sum(1 for call in self.calls if call[0] == name)


# --------------------------------------------------------------------------
# 六、循环本体
# --------------------------------------------------------------------------

def _tool_message(call_id, result):
    return {
        "role": "tool",
        "tool_call_id": call_id,
        "content": json.dumps(result, ensure_ascii=False, allow_nan=False),
    }


# 写操作的作用状态：只有拿到 ok 回执才叫确认，异常或坏回执是"不知道"。
EFFECT_CONFIRMED = "confirmed"
EFFECT_UNKNOWN = "unknown"


def _effect_label(call_id, name, key):
    return f"{name}({key[1]})#{call_id}"


def run_loop(chat, toolkit, budget=None, clock=None, cancel=None,
             max_calls_per_turn=None):
    """受控 Agent 循环：请求模型 → 判定 → 校验分派 → 回传 → 记账 → 停止判断。

    参数：
      * ``chat(messages, tools)``：模型入口，任何满足协议的替身或真实适配层。
      * ``toolkit``：``Toolkit`` 实例，工具在这里真实执行，并记录被调用次数。
      * ``budget`` / ``clock`` / ``cancel``：预算、时钟、取消令牌。
      * ``max_calls_per_turn``：单轮请求上限；只有 ``None`` 落到默认值，
        传 0 会在执行任何工作之前直接报错（0 不是"用默认额度"）。
    返回 ``LoopResult``；"按规则停止"不抛异常。会向上传播的只有两类：
    模型入口自身抛出的异常（传播前先把这次尝试计入调用账目），
    以及无效配置。
    """
    budget = budget or Budget()
    clock = clock or ManualClock()
    cancel = cancel or CancelToken()
    per_turn = (LOOP_LIMITS["max_calls_per_turn"] if max_calls_per_turn is None
                else max_calls_per_turn)
    if not isinstance(per_turn, int) or isinstance(per_turn, bool) or per_turn < 1:
        raise ValueError(f"max_calls_per_turn 须为不小于 1 的整数，收到 {per_turn!r}。")
    # 时长的起点在这里钉死：晚一步绑定就会把已经走过的时钟当成循环内部耗时。
    budget.bind_clock(clock)
    specs = {spec["name"]: spec for spec in toolkit.tool_specs()}

    messages = copy.deepcopy(toolkit.initial_messages)
    record = RunRecord()
    attempted = set()       # 已经发起过的 (工具, 参数) 请求
    effects = []            # 写操作清单：带状态（已确认 / 结果未知）
    stopped = None          # 停止原因
    detail = None           # 人类可读说明
    answer = None

    while True:
        # 检查点 1：发起模型调用之前。
        try:
            cancel.checkpoint(f"回合 {budget.steps + 1} 的模型调用之前")
        except Cancelled as exc:
            stopped, detail = "cancelled", str(exc)
            break
        reason = budget.check_model_call(clock)
        if reason:
            stopped, detail = reason, f"预算检查在模型调用之前拒绝：{reason}"
            break

        # ②③ 请求模型并取回这一回合。模型入口自己抛异常时（超时、5xx），
        # 这次调用尝试已经发生（是否产生费用本例无从判断）：先按"用量未知"
        # 记一次尝试，再让异常继续向上传播（06.3 的边界）。
        try:
            turn = chat(copy.deepcopy(messages),
                        tool_definitions(toolkit.tool_specs()))
        except Exception:
            budget.charge_model_call(None, source=USAGE_MISSING)
            raise
        normalized = None
        usage = turn.get("usage") if isinstance(turn, dict) else None
        # 记账：调用已经发生，无论返回是否可用，次数与用量都要记。
        budget.charge_model_call(usage,
                                 source=USAGE_PROVIDER if isinstance(usage, dict)
                                 else USAGE_MISSING)
        try:
            normalized = normalize_assistant_turn(turn)
        except ModelOutputError as exc:
            stopped, detail = "model_output_invalid", str(exc)
            record.add_step(
                step_index=budget.steps + 1, decision="模型返回无法判定",
                calls=[], usage=usage, budget_left=budget.remaining(),
                clock_now=clock.now(), stop_reason=stopped,
            )
            break

        calls = normalized["tool_calls"]

        if not calls:
            answer = normalized["content"]
            # 最后一条响应的接纳策略（06.5）：取消与截止优先于"算完成"。
            # 这里刻意不用 check_model_call：那会把恰好用完次数的合法完成
            # 误判成预算耗尽。
            if cancel.cancelled():
                stopped = "cancelled"
                detail = (f"模型调用期间收到取消（原因 {cancel.reason}）："
                          "文本保留供检查，但不算正常完成")
            else:
                stopped = budget.check_final_answer(clock)
                detail = {
                    "wall_clock_deadline": "截止时刻已过：这条文本保留供检查，"
                                           "但不算正常完成",
                    "usage_unknown": "最终回答缺少用量，无法证明仍在 token 预算内；"
                                     "示例不把'不知道'当成没超",
                }.get(stopped)
            if stopped is None:
                stopped, detail = ("final_answer",
                                   "模型给出文本回答且没有新的工具请求")
            else:
                record.note(f"接纳策略拒绝这条最终回答：{stopped}")
            # 无论是否算完成，这条文本都是对话的一部分：写回消息表，
            # 读者拿它继续对话时不缺尾，也看得出它没被接纳。
            messages.append({"role": "assistant", "content": answer})
            record.add_step(
                step_index=budget.steps + 1, decision=stopped,
                calls=[], usage=usage, budget_left=budget.remaining(),
                clock_now=clock.now(), stop_reason=stopped,
                final_answer=answer,
            )
            budget.charge_step()
            break

        # 有工具请求：先整批检查结构，再逐条走检查点。
        try:
            check_call_batch(calls)
        except ProtocolError as exc:
            stopped, detail = "protocol_error", str(exc)
            record.add_step(
                step_index=budget.steps + 1, decision="protocol_error",
                calls=[], usage=usage, budget_left=budget.remaining(),
                clock_now=clock.now(), stop_reason=stopped,
            )
            break

        if len(calls) > per_turn:
            record.note(f"单轮请求 {len(calls)} 条，超过上限 {per_turn}："
                        "超出的请求明确拒绝并回传结果，不静默丢弃")
        if normalized["content"] and normalized["content"].strip():
            # 可见文本与工具请求同时出现时，文本只是"打算做什么"的说明。
            # 执行证据只有下面每条请求对应的工具结果消息。
            record.note(f"回合 {budget.steps + 1} 可见文本（说明，不是执行证据）："
                        f"{normalized['content'].strip()[:60]}")
        messages.append({"role": "assistant", "content": normalized["content"],
                         "tool_calls": calls})

        step_entries = []
        batch_stopped = None
        for position, call in enumerate(calls):
            function = call["function"]
            name = function["name"]
            call_id = call["id"]
            entry = {"position": position, "id": call_id, "name": name,
                     "arguments": function["arguments"]}

            # 检查点 2：每一条工具请求之前。
            if batch_stopped is not None:
                reason = batch_stopped
            elif len(calls) > per_turn and position >= per_turn:
                # 超出单轮上限：不执行，但必须回传一条对应结果。
                reason = "max_tool_calls"
                entry["refused"] = "超出单轮上限"
            else:
                try:
                    cancel.checkpoint(f"工具 {name} 执行之前")
                except Cancelled as exc:
                    reason = "cancelled"
                    batch_stopped = reason
                    detail = str(exc)
                    entry["refused"] = "取消"
                else:
                    reason = budget.check_tool_call(clock)
                    if reason:
                        batch_stopped = reason
                        entry["refused"] = reason

            if reason:
                result = error_result(
                    _REFUSAL_CODES.get(reason, "BUDGET_EXCEEDED"),
                    f"未执行（{reason}）：本条请求没有产生任何工具效果。",
                )
                messages.append(_tool_message(call_id, result))
                entry["result_code"] = result["error"]["code"]
                entry["executed"] = False
                step_entries.append(entry)
                continue

            spec = specs.get(name)
            if spec is None:
                result = error_result("UNKNOWN_TOOL", "该工具不在允许表中。")
                messages.append(_tool_message(call_id, result))
                entry["result_code"] = "UNKNOWN_TOOL"
                entry["executed"] = False
                step_entries.append(entry)
                continue

            try:
                args = validate_arguments(spec, function["arguments"])
            except ValueError as exc:
                result = error_result("INVALID_ARGUMENTS", str(exc))
                messages.append(_tool_message(call_id, result))
                entry["result_code"] = "INVALID_ARGUMENTS"
                entry["executed"] = False
                step_entries.append(entry)
                continue

            key = canonical_call_key(name, args)
            if key in attempted:
                # 同一请求已经发起过。这里先分读/写，再看额度：
                # 重复额度**只**放松读工具（读两次拿不到新证据，但无害），
                # 写请求无论有没有额度都不重放——额度买到的是第二次副作用。
                replayable = (spec["read_only"] and budget.max_repeated_calls
                              and budget.repeated_calls < budget.max_repeated_calls)
                if replayable:
                    budget.note_repeated_call()
                    record.note(f"允许一次重复（读工具）：{name}({key[1]})")
                else:
                    code = ("NOT_EXECUTED_DUPLICATE_WRITE" if spec["side_effects"]
                            else "NOT_EXECUTED_NO_PROGRESS")
                    why = ("写操作不重复执行" if spec["side_effects"]
                           else "读工具不会再产生新证据")
                    if spec["side_effects"] and budget.max_repeated_calls:
                        why += "（重复额度只放松读请求）"
                    result = error_result(code,
                                          f"同一请求已经发起过（{why}），本条未执行。")
                    messages.append(_tool_message(call_id, result))
                    entry["result_code"] = code
                    entry["executed"] = False
                    step_entries.append(entry)
                    batch_stopped = "repeated_no_progress"
                    detail = f"重复请求被拒绝执行：{name}({key[1]})（{why}）"
                    continue

            attempted.add(key)  # 发起过就登记：失败的请求重复出现同样算无进展
            if spec["side_effects"]:
                # 写操作：发起之前先记一条"结果未知"，拿到 ok 回执才改成"已确认"。
                # 异常或坏回执留在"未知"——失败不能推断成没写。
                effects.append({"effect": _effect_label(call_id, name, key),
                                "status": EFFECT_UNKNOWN})
            try:
                result = toolkit.invoke(name, args)
            except Exception as exc:  # noqa: BLE001 - 工具异常不能变成空成功
                print(f"工具内部错误类型：{type(exc).__name__}", file=sys.stderr)
                result = error_result("TOOL_FAILED", "工具执行失败，未取得有效结果。")
            budget.charge_tool_call()
            if result.get("ok") and spec["side_effects"]:
                for item in effects:
                    if item["effect"] == _effect_label(call_id, name, key):
                        item["status"] = EFFECT_CONFIRMED
            messages.append(_tool_message(call_id, result))
            entry["result_code"] = (
                "ok" if result.get("ok") else result["error"]["code"]
            )
            entry["executed"] = True
            step_entries.append(entry)

        budget.charge_step()
        record.add_step(
            step_index=budget.steps, decision="tool_calls",
            calls=step_entries, usage=usage, budget_left=budget.remaining(),
            clock_now=clock.now(),
            stop_reason=batch_stopped,
        )

        if batch_stopped:
            stopped, detail = batch_stopped, detail or f"回合内停止：{batch_stopped}"
            break
        if budget.usage_unknown and budget.fail_on_usage_unknown:
            stopped, detail = "usage_unknown", (
                "响应缺少用量，无法证明仍在 token 预算内；"
                "示例选择停止而不是按 0 记账"
            )
            break
        if len(messages) > LOOP_LIMITS["max_messages"]:
            stopped, detail = "protocol_error", "消息数超过示例上限，停止以避免无界增长"
            break


    result = LoopResult(
        stop_reason=stopped, detail=detail, answer=answer, messages=messages,
        record=record, budget=budget, clock=clock, toolkit=toolkit,
        side_effects=tuple(effects),
    )
    return result


class RunRecord:
    """运行记录：步骤、调用标识、动作、结果类别、消耗与停止原因。

    不记录凭据，也不声称记录了模型内部推理——这里只有可见文本与工具结果。
    """

    def __init__(self):
        self.steps = []
        self.notes = []

    def add_step(self, **fields):
        self.steps.append(fields)

    def note(self, text):
        self.notes.append(text)

    @staticmethod
    def _brief(remaining):
        parts = [f"回合 {remaining['steps']}", f"模型 {remaining['model_calls']}",
                 f"工具 {remaining['tool_calls']}"]
        if remaining["tokens"] is not None:
            parts.append(f"token {remaining['tokens']}")
        if remaining["deadline_at"] is not None:
            parts.append(f"截止@{remaining['deadline_at']}s")
        return "/".join(parts)

    def table(self):
        lines = []
        for step in self.steps:
            lines.append(
                f"回合 {step['step_index']} | 决策={step['decision']}"
                f" | 时钟={round(step['clock_now'], 2)}s"
                f" | 剩余={self._brief(step['budget_left'])}"
                + (f" | 停止={step['stop_reason']}" if step.get("stop_reason") else "")
            )
            for call in step["calls"]:
                lines.append(
                    f"    {call['position'] + 1}. {call['id']} {call['name']}"
                    f"{call['arguments']} → {call.get('result_code', '未回传')}"
                    + (f"（拒绝：{call['refused']}）" if call.get("refused") else "")
                )
        return "\n".join(lines)


class LoopResult:
    """循环返回值：正文与测试都通过它读取"实际发生了什么"。

    两个作用清单字段服务不同问题：

    * ``side_effects``：带状态的结构化记录，``{"effect", "status"}``，
      状态只有 ``confirmed``（拿到 ``ok`` 回执）与 ``unknown``
      （发起过，但异常或回执不合格——**不能推断成没写**）两种。
    * ``pending_side_effects``：给人与日志看的一行式清单，两种状态都列出。
      停止时它为空，才真的表示"这个循环没产生过任何写作用"。
    """

    def __init__(self, stop_reason, detail, answer, messages, record, budget,
                 clock, toolkit, side_effects=()):
        self.stop_reason = stop_reason
        self.detail = detail
        self.answer = answer
        self.messages = messages
        self.record = record
        self.budget = budget
        self.clock = clock
        self.toolkit = toolkit
        self.side_effects = side_effects

    @property
    def pending_side_effects(self):
        labels = {EFFECT_CONFIRMED: "已确认", EFFECT_UNKNOWN: "结果未知"}
        return tuple(f"{item['effect']} {labels[item['status']]}"
                     for item in self.side_effects)

    @property
    def confirmed_side_effects(self):
        return tuple(item["effect"] for item in self.side_effects
                     if item["status"] == EFFECT_CONFIRMED)

    @property
    def unknown_side_effects(self):
        return tuple(item["effect"] for item in self.side_effects
                     if item["status"] == EFFECT_UNKNOWN)

    @property
    def model_calls(self):
        return self.budget.model_calls

    @property
    def tool_calls_executed(self):
        return self.budget.tool_calls

    @property
    def completed(self):
        return self.stop_reason == "final_answer"

    def tokens(self):
        return dict(self.budget.tokens_from)

    def tool_call_ids(self):
        """请求 ID 与结果 ID 是否一一对应——循环层的结构自检。"""
        requested = [
            call["id"] for message in self.messages
            if message.get("tool_calls") for call in message["tool_calls"]
        ]
        returned = [
            message["tool_call_id"] for message in self.messages
            if message.get("role") == "tool"
        ]
        return {
            "requested": len(requested),
            "returned": len(returned),
            "matched": requested == returned,
            "missing": [cid for cid in requested if cid not in returned],
        }
