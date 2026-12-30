"""第 04 章离线演示：请求/响应、流式增量、三层判定与错误分支。

运行（项目根目录）：
    python3 docs/content-drafts/model-api-structured-output/examples/api_samples.py

所有请求、响应、流式片段与错误体**均为虚构教学数据**，
不是任何真实模型的实测输出；本示例不联网、不产生费用。
解析与校验逻辑在 model_api_parsing.py，与本演示、测试共用同一套规则。
"""

import copy
import json

from model_api_parsing import (
    TRIAGE_SCHEMA,
    anthropic_stream_ready,
    assemble_anthropic_stream,
    assemble_openai_stream,
    classify_http_error,
    classify_output,
    extract_anthropic_message,
    extract_openai_completion,
    openai_stream_ready,
    parse_sse_stream,
    should_retry,
)

# ---------------------------------------------------------------------------
# 1. 请求：沿用第 03 章 NoteFlow 工单分诊案例
# ---------------------------------------------------------------------------

# 教学摘要版系统提示；完整任务书见第 03 章 3.1（规则一致，不另造分类）。
SYSTEM_PROMPT = (
    "你是 NoteFlow 客服台的分诊助手。读一条工单，只输出一个 JSON 对象，"
    "包含 category、urgency、summary、needs_human 四个字段，不要输出其他文本。"
    "判定规则与第 03 章任务书一致。"
)

TICKET = "登录时一直提示验证码错误，账号进不去，已经试了半个小时。"

# 请求里声明的 Schema 直接取自本地检查器用的同一份 TRIAGE_SCHEMA（深拷贝，
# 避免请求体与 Schema 常量互相改写）。这里不再手抄第二份规则，
# "请求声明的约束"与"程序执行的约束"才是同一个规则源。
REQUEST_OPENAI_STYLE = {
    "model": "demo-model-x",  # 虚构模型 ID
    "messages": [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": TICKET},
    ],
    "temperature": 0.2,
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "triage_result",
            "strict": True,
            "schema": copy.deepcopy(TRIAGE_SCHEMA),
        },
    },
}

TRIAGE_JSON = json.dumps(
    {
        "category": "bug",
        "urgency": "high",
        "summary": "无法登录，验证码持续报错",
        "needs_human": True,
    },
    ensure_ascii=False,
)

# ---------------------------------------------------------------------------
# 2. 非流式响应样本（虚构）
# ---------------------------------------------------------------------------

RESPONSE_OPENAI_OK = {
    "id": "chatcmpl-demo-1",
    "object": "chat.completion",
    "model": "demo-model-x",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": TRIAGE_JSON},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 312, "completion_tokens": 41, "total_tokens": 353},
}

RESPONSE_OPENAI_WITH_REASONING = {
    "id": "chatcmpl-demo-2",
    "object": "chat.completion",
    "model": "demo-model-x",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                # 思考模式接口可能单独返回推理文本；它不是可见回答的一部分
                "reasoning_content": "工单说账号进不去且仍在发生，属于 bug，urgency 应为 high……",
                "content": TRIAGE_JSON,
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 312, "completion_tokens": 96, "total_tokens": 408},
}

RESPONSE_OPENAI_TRUNCATED = {
    "id": "chatcmpl-demo-3",
    "object": "chat.completion",
    "model": "demo-model-x",
    "choices": [
        {
            "index": 0,
            # 输出上限过小，JSON 在中途被切断
            "message": {"role": "assistant", "content": '{"category": "bug", "urgency": "hi'},
            "finish_reason": "length",
        }
    ],
    "usage": {"prompt_tokens": 312, "completion_tokens": 8, "total_tokens": 320},
}

RESPONSE_OPENAI_TOOLCALLS = {
    "id": "chatcmpl-demo-4",
    "object": "chat.completion",
    "model": "demo-model-x",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": None,  # 携带工具请求时 content 可以为 null
                "tool_calls": [
                    {
                        "id": "call_demo_1",
                        "type": "function",
                        "function": {
                            "name": "get_paper_record",
                            "arguments": '{"paper_id":"paper-001"}',
                        },
                    }
                ],
            },
            "finish_reason": "tool_calls",
        }
    ],
    "usage": {"prompt_tokens": 260, "completion_tokens": 24, "total_tokens": 284},
}

RESPONSE_ANTHROPIC_OK = {
    "id": "msg_demo_1",
    "type": "message",
    "role": "assistant",
    "model": "demo-model-y",  # 虚构模型 ID
    "content": [{"type": "text", "text": TRIAGE_JSON}],
    "stop_reason": "end_turn",
    "usage": {"input_tokens": 312, "output_tokens": 41},
}

RESPONSE_ANTHROPIC_WITH_THINKING = {
    "id": "msg_demo_2",
    "type": "message",
    "role": "assistant",
    "model": "demo-model-y",
    "content": [
        {"type": "thinking", "thinking": "先判断是否仍在发生：账号进不去，是……"},
        {"type": "text", "text": TRIAGE_JSON},
    ],
    "stop_reason": "end_turn",
    "usage": {"input_tokens": 312, "output_tokens": 120},
}

RESPONSE_ANTHROPIC_REFUSAL = {
    "id": "msg_demo_3",
    "type": "message",
    "role": "assistant",
    "model": "demo-model-y",
    "content": [{"type": "text", "text": "我不能按这个请求输出内容。"}],
    # 约束解码也不能排除拒答：此时文本可以不满足 Schema
    "stop_reason": "refusal",
    "usage": {"input_tokens": 312, "output_tokens": 18},
}

# ---------------------------------------------------------------------------
# 3. 流式样本（虚构）：同一次分诊的 SSE 事件文本
# ---------------------------------------------------------------------------

def _openai_chunk(delta=None, finish_reason=None, usage=None):
    payload = {"choices": []}
    if usage is not None:
        payload["usage"] = usage
    if delta is not None or finish_reason is not None:
        choice = {"index": 0, "delta": delta or {}}
        if finish_reason is not None:
            choice["finish_reason"] = finish_reason
        payload["choices"] = [choice]
    return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


def _openai_error_chunk(message):
    """流里混入错误体的事件（OpenAI 风格：payload 顶层带 error 对象）。"""
    return ("data: " + json.dumps(
        {"error": {"type": "server_error", "message": message}},
        ensure_ascii=False) + "\n\n")


# 增量片段刻意把 JSON 与中文切碎：单看任何一片都不是合法 JSON
_OPENAI_CONTENT_FRAGMENTS = [
    '{"categ',
    'ory": "bug",',
    ' "urgency": "high",',
    ' "summary": "无法登',
    '录，验证码持续报错",',
    ' "needs_human": true}',
]

_OPENAI_DONE_EVENT = "data: [DONE]\n\n"

OPENAI_STREAM_TEXT = "".join(
    [_openai_chunk(delta={"role": "assistant", "content": ""})]
    + [_openai_chunk(delta={"content": piece}) for piece in _OPENAI_CONTENT_FRAGMENTS]
    + [
        _openai_chunk(finish_reason="stop"),
        # stream_options 开启 include_usage 时，用量在末尾单独一块
        _openai_chunk(usage={"prompt_tokens": 312, "completion_tokens": 41,
                             "total_tokens": 353}),
        _OPENAI_DONE_EVENT,
    ]
)

# 反例 A：文本已经拼完整、结束原因也是 stop，但终止标记 [DONE] 没收到
# （连接被切掉最后一块）——"看起来能解析"不等于"这次响应完成了"。
OPENAI_STREAM_NO_DONE_TEXT = OPENAI_STREAM_TEXT[: -len(_OPENAI_DONE_EVENT)]

# 反例 B：终止标记收到了，但 finish_reason 是 length：
# 输出上限把 JSON 切断，后面的片段根本不会来。
OPENAI_STREAM_LENGTH_TEXT = "".join(
    [_openai_chunk(delta={"role": "assistant", "content": ""})]
    + [_openai_chunk(delta={"content": piece})
       for piece in _OPENAI_CONTENT_FRAGMENTS[:4]]
    + [
        _openai_chunk(finish_reason="length"),
        _OPENAI_DONE_EVENT,
    ]
)

# 反例 C：文本完整、结束原因 stop、[DONE] 也收到了，但流里出现 error 事件。
# 只盯 [DONE] 的调用方会把它当成功；error 必须进 problems。
OPENAI_STREAM_ERROR_TEXT = "".join(
    [_openai_chunk(delta={"role": "assistant", "content": ""})]
    + [_openai_chunk(delta={"content": piece}) for piece in _OPENAI_CONTENT_FRAGMENTS]
    + [
        _openai_error_chunk("上游模型暂时不可用（虚构）"),
        _openai_chunk(finish_reason="stop"),
        _OPENAI_DONE_EVENT,
    ]
)


def _anthropic_event(name, payload):
    return (
        "event: " + name + "\n"
        + "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"
    )


_ANTHROPIC_CONTENT_FRAGMENTS = [
    '{"categ',
    'ory": "bug", "urgency"',
    ': "high", "summary": "无法登录，验证码持续报错",',
    ' "needs_human": true}',
]


def _anthropic_delta_events(fragments):
    return [
        _anthropic_event("content_block_delta", {
            "type": "content_block_delta", "index": 0,
            "delta": {"type": "text_delta", "text": piece},
        })
        for piece in fragments
    ]


_ANTHROPIC_STREAM_HEAD = [
    _anthropic_event("message_start", {
        "type": "message_start",
        "message": {"id": "msg_demo_4", "role": "assistant",
                    "model": "demo-model-y", "content": [],
                    "usage": {"input_tokens": 312, "output_tokens": 1}},
    }),
    _anthropic_event("content_block_start", {
        "type": "content_block_start", "index": 0,
        "content_block": {"type": "text", "text": ""},
    }),
    _anthropic_event("ping", {"type": "ping"}),
]

ANTHROPIC_STREAM_TEXT = "".join(
    _ANTHROPIC_STREAM_HEAD
    + _anthropic_delta_events(_ANTHROPIC_CONTENT_FRAGMENTS)
    + [
        _anthropic_event("content_block_stop",
                         {"type": "content_block_stop", "index": 0}),
        _anthropic_event("message_delta", {
            "type": "message_delta",
            "delta": {"stop_reason": "end_turn"},
            "usage": {"output_tokens": 41},
        }),
        _anthropic_event("message_stop", {"type": "message_stop"}),
    ]
)

# 反例：终止事件都收到了，但 stop_reason 是 max_tokens（被上限切断）。
# 拒答 refusal、工具请求 tool_use 同理——不能仅凭文本碰巧能解析就当分诊成功。
ANTHROPIC_STREAM_MAX_TOKENS_TEXT = "".join(
    _ANTHROPIC_STREAM_HEAD
    + _anthropic_delta_events(_ANTHROPIC_CONTENT_FRAGMENTS[:2])
    + [
        _anthropic_event("content_block_stop",
                         {"type": "content_block_stop", "index": 0}),
        _anthropic_event("message_delta", {
            "type": "message_delta",
            "delta": {"stop_reason": "max_tokens"},
            "usage": {"output_tokens": 8},
        }),
        _anthropic_event("message_stop", {"type": "message_stop"}),
    ]
)


def chunk_bytes(text, size):
    """把文本编码为 UTF-8 后按固定字节数切碎。

    切分点会落在多字节中文字符中间——这正是真实网络分块的常态，
    解析端不能假设每块恰好是完整字符。
    """
    raw = text.encode("utf-8")
    return [raw[i:i + size] for i in range(0, len(raw), size)]


# ---------------------------------------------------------------------------
# 4. 接口错误样本（虚构）
# ---------------------------------------------------------------------------

ERROR_401_OPENAI_STYLE = (401, {
    "error": {"message": "Incorrect API key provided（虚构）",
              "type": "invalid_request_error", "code": "invalid_api_key"},
})
ERROR_400_BAILIAN_STYLE = (400, {
    # 百炼原生接口的错误体风格：code + message + request_id（字段名以官方错误码页为准）
    "code": "InvalidParameter",
    "message": "temperature should be in [0.0, 2.0)（虚构示例）",
    "request_id": "req-demo-400",
})
# 四个同为 429 的样本：状态码一样，具体原因与动作由错误体区分。
ERROR_429_ANTHROPIC_STYLE = (429, {
    "type": "error",
    "error": {"type": "rate_limit_error",
              "message": "Rate limit exceeded（虚构）"},
})
ERROR_429_OPENAI_QUOTA = (429, {
    # 余额/额度不足：退避多久都不会自己恢复，必须先修账号侧
    "error": {"message": "You exceeded your current quota（虚构）",
              "type": "insufficient_user_quota", "code": "insufficient_quota"},
})
ERROR_429_UNKNOWN = (429, {
    # 没有可辨认的 code/type：这种 429 不能自动判成瞬时限流
    "error": {"message": "Request was rejected（虚构，未给出错误码）"},
})
ERROR_429_ANTHROPIC_SPEND_CAP = (429, {
    # 官方判别字段：与限速同一个 error.type，靠 details.error_code 区分；
    # 这一类没有 retry-after，退避到下个周期之前都会一直失败
    "type": "error",
    "error": {
        "type": "rate_limit_error",
        "message": "You have reached your API usage limits（虚构）",
        "details": {"error_code": "enforced_spend_limit_reached"},
    },
})
ERROR_500_ANTHROPIC_STYLE = (500, {
    "type": "error",
    "error": {"type": "api_error", "message": "Internal server error（虚构）"},
})

# ---------------------------------------------------------------------------
# 演示
# ---------------------------------------------------------------------------

def _show(title):
    print()
    print("=" * 62)
    print(title)
    print("=" * 62)


def demo_request():
    _show("1. 请求体（OpenAI 兼容风格，虚构模型 demo-model-x）")
    print(json.dumps(REQUEST_OPENAI_STYLE, ensure_ascii=False, indent=2)[:900])
    print("……（截断展示；response_format.json_schema.schema 直接取自 TRIAGE_SCHEMA 的"
          "深拷贝，与本地检查器同一规则源）")


def demo_responses():
    _show("2. 非流式响应：从字段中取出可见文本")

    text, info = extract_openai_completion(RESPONSE_OPENAI_OK)
    print("OpenAI 风格 text =", text)
    print("  finish_reason =", info["finish_reason"], "| usage =", info["usage"])

    text, info = extract_openai_completion(RESPONSE_OPENAI_WITH_REASONING)
    print("思考模式：可见文本与推理内容分开返回")
    print("  text =", text)
    print("  reasoning（不并入回答）=", info["reasoning"][:24], "……")

    text, info = extract_anthropic_message(RESPONSE_ANTHROPIC_WITH_THINKING)
    print("Anthropic 风格：content 是块数组，thinking 块数 =",
          info["thinking_blocks"])
    print("  text =", text)

    text, info = extract_openai_completion(RESPONSE_OPENAI_TOOLCALLS)
    print("content 为 null 且携带工具请求：text =", text)
    print("  problems =", info["problems"], "（处理归第 05 章）")

    text, info = extract_anthropic_message(RESPONSE_ANTHROPIC_REFUSAL)
    print("拒答样本：stop_reason =", info["stop_reason"],
          "| refused =", info["refused"])
    print("  text =", text, "——约束解码不能排除拒答，仍需程序检查")

    text, info = extract_openai_completion(RESPONSE_OPENAI_TRUNCATED)
    layer, problems = classify_output(text)
    print("截断样本：finish_reason =", info["finish_reason"],
          "| truncated =", info["truncated"])
    print("  三层判定 layer =", layer, "| problems =", problems)


def _stream_gate(label, text, info, incomplete, ready):
    """演示调用方的完成门槛：门槛过了才把文本交给三层判定。

    工具请求（finish_reason=tool_calls / stop_reason=tool_use）、拒答
    （refusal）、被上限切断（length / max_tokens）都可能凑出一段
    "看起来能解析"的文本；只有上面四条门槛全过，才认为这次分诊完成了。
    """
    accepted, blocking = ready(info, incomplete)
    print(f"  {label}")
    print(f"    拼装文本 = {text if text else '（暂时还没有可显示的完整片段）'}")
    print(f"    完成门槛 accepted = {accepted}")
    for problem in blocking:
        print(f"      - {problem}")
    if accepted:
        layer, problems = classify_output(text)
        print(f"    门槛通过后才做三层判定：layer = {layer} | problems = {problems}")
    else:
        # 门槛拒绝时不做分诊判定：已拼出的增量只用于展示进度或排障，
        # 不能因为 json.loads 恰好成功就当成一次成功的分诊结果。
        print("    门槛未通过：本次响应不算完成，已收到的增量不进入分诊结果")


def demo_streaming():
    _show("3. 流式：字节块 → SSE 事件 → 增量文本 → 完成门槛")

    byte_chunks = chunk_bytes(OPENAI_STREAM_TEXT, 9)
    print(f"OpenAI 风格 SSE 共 {len(byte_chunks)} 个字节块（每块 9 字节）")
    broken = 0
    for chunk in byte_chunks:
        try:
            chunk.decode("utf-8")
        except UnicodeDecodeError:
            broken += 1
    print(f"  其中 {broken} 个块单独不是合法 UTF-8（切进了多字节中文字符）")

    events, incomplete = parse_sse_stream(byte_chunks)
    text, info = assemble_openai_stream(events)
    print("  还原事件数 =", len(events), "| incomplete =", incomplete,
          "| [DONE] =", info["done"])
    print("  与非流式一致 =", text == TRIAGE_JSON, "| usage =", info["usage"])
    _stream_gate("① 正常流（OpenAI 风格）", text, info, incomplete,
                 openai_stream_ready)

    events, incomplete = parse_sse_stream(chunk_bytes(ANTHROPIC_STREAM_TEXT, 7))
    text, info = assemble_anthropic_stream(events)
    print("Anthropic 风格：还原事件数 =", len(events),
          "| started =", info["started"], "| stopped =", info["stopped"],
          "| stop_reason =", info["stop_reason"])
    print("  usage =", info["usage"], "| 与非流式一致 =", text == TRIAGE_JSON)
    _stream_gate("② 正常流（Anthropic 风格）", text, info, incomplete,
                 anthropic_stream_ready)

    # ③ 中断：只喂前 14 个字节块。未被空行终止的残片不补换行、不派发，
    #    所以 [DONE] 不会被伪造出来，门槛第一条与第二条同时拒绝。
    events, incomplete = parse_sse_stream(chunk_bytes(OPENAI_STREAM_TEXT, 9)[:14])
    text, info = assemble_openai_stream(events)
    print(f"③ 连接中断（只喂前 14 个字节块）：还原事件数 = {len(events)}"
          f"（[DONE] 未被派发）| incomplete = {incomplete}"
          f" | finish_reason = {info['finish_reason']}")
    _stream_gate("门槛判定：", text, info, incomplete, openai_stream_ready)

    # ④ 文本已完整、结束原因也是 stop，但终止标记没收到：
    #    "能解析"不等于"已完成"，这里必须拒绝。
    events, incomplete = parse_sse_stream(chunk_bytes(OPENAI_STREAM_NO_DONE_TEXT, 9))
    text, info = assemble_openai_stream(events)
    print(f"④ 文本完整但没收到 [DONE]：文本 == TRIAGE_JSON ="
          f" {text == TRIAGE_JSON} | done = {info['done']}")
    _stream_gate("门槛判定：", text, info, incomplete, openai_stream_ready)

    # ⑤ 终止标记收到了，但 finish_reason=length：输出被上限切断。
    events, incomplete = parse_sse_stream(chunk_bytes(OPENAI_STREAM_LENGTH_TEXT, 9))
    text, info = assemble_openai_stream(events)
    print(f"⑤ 已收到 [DONE] 但 finish_reason = {info['finish_reason']}"
          f"（truncated = {info['truncated']}）")
    _stream_gate("门槛判定：", text, info, incomplete, openai_stream_ready)

    # ⑥ 文本完整、[DONE] 也收到了，但流里有 error 事件：走错误分支。
    events, incomplete = parse_sse_stream(chunk_bytes(OPENAI_STREAM_ERROR_TEXT, 9))
    text, info = assemble_openai_stream(events)
    print(f"⑥ 含 error 事件的流：文本 == TRIAGE_JSON = {text == TRIAGE_JSON}"
          f" | done = {info['done']}")
    _stream_gate("门槛判定：", text, info, incomplete, openai_stream_ready)

    # ⑦ Anthropic 风格：stop_reason=max_tokens 同样不算完成。
    events, incomplete = parse_sse_stream(
        chunk_bytes(ANTHROPIC_STREAM_MAX_TOKENS_TEXT, 7))
    text, info = assemble_anthropic_stream(events)
    print(f"⑦ Anthropic stop_reason = {info['stop_reason']}"
          f"（truncated = {info['truncated']}）")
    _stream_gate("门槛判定：", text, info, incomplete, anthropic_stream_ready)

    # ⑧ 尾随事件想改写结束原因与用量：⑦ 的 stop_reason 是 max_tokens，
    #    message_stop 之后再补一条"end_turn + output_tokens=9999"。
    #    终止后的事件一律不采信：状态保持原样，门槛靠第四条拦住。
    tampered = list(events)
    tampered.append({"event": "message_delta", "data": json.dumps(
        {"type": "message_delta", "delta": {"stop_reason": "end_turn"},
         "usage": {"output_tokens": 9999}})})
    text_after, info_after = assemble_anthropic_stream(tampered)
    print(f"⑧ message_stop 之后再发一条 message_delta（想改成 end_turn、"
          f"并把用量写成 9999）：stop_reason = {info_after['stop_reason']}"
          f" | usage = {info_after['usage']}")
    _stream_gate("门槛判定：", text_after, info_after, incomplete,
                 anthropic_stream_ready)

    print("小结：完成门槛四条——事件流无残片、收到终止标记、"
          "结束原因允许完成、无解析/协议问题；")
    print("      工具请求（tool_calls/tool_use）、拒答（refusal）、"
          "截断（length/max_tokens）的文本即使碰巧能解析，"
          "也不能当成一次成功的分诊。")


def demo_three_layers():
    _show("4. 三层判定：可解析 / 结构合规 / 契约合规")

    samples = [
        ("合规输出", TRIAGE_JSON),
        ("相邻合法：other/low/false", json.dumps(
            {"category": "other", "urgency": "low",
             "summary": "与产品无关的寒暄", "needs_human": False},
            ensure_ascii=False)),
        ("相邻合法：complaint/medium/true", json.dumps(
            {"category": "complaint", "urgency": "medium",
             "summary": "多次反馈未解决，要求跟进", "needs_human": True},
            ensure_ascii=False)),
        ("解析失败：截断的 JSON", '{"category": "bug", "urgency": "hi'),
        ("解析失败：混入其他文本", "这是分诊结果：{\"category\": \"bug\"}"),
        ("结构不符：合法 JSON 但不是对象（数组）", "[]"),
        ("结构不符：合法 JSON 但不是对象（null）", "null"),
        ("结构不符：缺 needs_human", json.dumps(
            {"category": "bug", "urgency": "high", "summary": "无法登录"})),
        ("结构不符：多一个字段", json.dumps(
            {"category": "bug", "urgency": "high", "summary": "无法登录",
             "needs_human": True, "confidence": 0.9})),
        ("结构不符：needs_human 是字符串", json.dumps(
            {"category": "bug", "urgency": "high", "summary": "无法登录",
             "needs_human": "true"})),
        ("结构不符：枚举外取值", json.dumps(
            {"category": "urgent", "urgency": "high", "summary": "无法登录",
             "needs_human": True})),
        ("契约不符：complaint 但 needs_human=false", json.dumps(
            {"category": "complaint", "urgency": "medium",
             "summary": "对处理速度不满", "needs_human": False})),
        ("契约不符：invalid 但 urgency=high", json.dumps(
            {"category": "invalid", "urgency": "high",
             "summary": "输入为空", "needs_human": True})),
        ("契约不符：invalid 自拟 summary", json.dumps(
            {"category": "invalid", "urgency": "low",
             "summary": "好像是一条广告", "needs_human": False},
            ensure_ascii=False)),
        ("契约不符：summary 41 字", json.dumps(
            {"category": "question", "urgency": "low",
             "summary": "问" + "长" * 40, "needs_human": False},
            ensure_ascii=False)),
    ]
    for title, raw in samples:
        layer, problems = classify_output(raw)
        mark = "通过" if layer == "ok" else layer
        print(f"  [{mark}] {title}")
        for problem in problems:
            print(f"      - {problem}")
    print("分层依据：parse_error 只看 JSON 文本本身是否合法；")
    print('[]、null、42、"hello" 都是合法 JSON，它们违反的是顶层 type，'
          "所以归入结构不符而不是解析失败。")
    print("注意：三层全部通过只说明机械检查通过，")
    print("分类语义是否正确要靠第 03 章的固定样例与人工评审。")


def demo_errors():
    _show("5. 接口错误分支与重试判定（教学版）")

    for status, body in (ERROR_401_OPENAI_STYLE, ERROR_400_BAILIAN_STYLE,
                         ERROR_429_ANTHROPIC_STYLE, ERROR_429_OPENAI_QUOTA,
                         ERROR_429_ANTHROPIC_SPEND_CAP, ERROR_429_UNKNOWN,
                         ERROR_500_ANTHROPIC_STYLE):
        # 状态码只给初步分类；429 必须读错误体才知道是限速还是额度
        kind = classify_http_error(status, body)
        retry, reason = should_retry(kind)
        print(f"  HTTP {status} → {kind}")
        print(f"    错误体（虚构）: {json.dumps(body, ensure_ascii=False)[:72]}……")
        print(f"    只读请求是否重试: {retry} —— {reason}")

    print("  同为 429 的动作不同：确认限速→有限退避重试；额度/余额不足或"
          "消费上限→先修账号侧/提额；读不出原因→保守不重试。"
          "消费上限与限速共用 rate_limit_error，只能靠 details.error_code 分开。")

    for side_effects in (False, True):
        retry, reason = should_retry("timeout", side_effects=side_effects)
        label = "有副作用" if side_effects else "只读"
        print(f"  超时（{label}请求）是否重试: {retry} —— {reason}")
    print("超时不代表未执行；能重试的只是本次模型请求，"
          "调用之后已经发生的下游副作用不能靠重跑整条流程来补偿。")
    print("完整的可靠重试与恢复设计归第 27 章。")


def main():
    print("第 04 章离线演示：全部样本为虚构教学数据，不是真实模型实测输出。")
    demo_request()
    demo_responses()
    demo_streaming()
    demo_three_layers()
    demo_errors()
    print()
    print("演示结束：解析与判定规则见 model_api_parsing.py，测试见 test_model_api.py。")


if __name__ == "__main__":
    main()
