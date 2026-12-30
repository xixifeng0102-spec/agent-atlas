"""第 05 章教学示例：一个工具阶段；默认离线，--live 才调用 Qwen。"""

import argparse
import copy
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


PAPER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_paper_record",
        "description": (
            "按已知 paper_id 查询虚构的教学论文记录。"
            "只读，不搜索主题、不下载全文；缺少编号时不要编造编号。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "paper_id": {
                    "type": "string",
                    "pattern": "^paper-[0-9]{3}$",
                    "description": "用户提供的论文编号，例如 paper-001",
                }
            },
            "required": ["paper_id"],
            "additionalProperties": False,
        },
    },
}

# 全部是虚构教学记录；不要把离线结果当作真实文献数据。
RECORDS = {
    "paper-001": {"title": "教学记录：工具选择实验", "status": "可借阅"},
    "paper-002": {"title": "教学记录：上下文管理实验", "status": "整理中"},
}


class ProtocolError(ValueError):
    """消息损坏，无法安全建立请求与结果对应关系。"""


def error_result(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON 不允许重复字段。")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("不接受非标准 JSON 数值常量。")


def validate_arguments(raw):
    """只验证本例的固定参数契约，不是通用 Schema 验证器。"""
    if not isinstance(raw, str) or len(raw) > 4096:
        raise ValueError("参数须为不超过 4096 字符的 JSON 字符串。")
    try:
        args = json.loads(
            raw, object_pairs_hook=unique_object, parse_constant=reject_constant
        )
    except (ValueError, RecursionError):
        raise ValueError("参数必须为有效 JSON，不能重复字段。") from None
    if not isinstance(args, dict) or set(args) != {"paper_id"}:
        raise ValueError("只接受必填字段 paper_id。")
    paper_id = args["paper_id"]
    if not isinstance(paper_id, str) or not re.fullmatch(r"paper-[0-9]{3}", paper_id):
        raise ValueError("paper_id 必须是 paper- 加三位数字。")
    return args


def get_paper_record(paper_id):
    record = RECORDS.get(paper_id)
    if record is None:
        return error_result("NOT_FOUND", "样例库中没有该编号的记录。")
    return {"ok": True, "data": {"paper_id": paper_id, **record}}


HANDLERS = {"get_paper_record": get_paper_record}


def tool_calls_from(message):
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ProtocolError("预期 assistant 消息。")
    calls = message.get("tool_calls")
    if calls is None:
        return []
    if not isinstance(calls, list) or len(calls) > 8:
        raise ProtocolError("本教学样例仅接受最多 8 个调用的列表。")
    return calls


def execute_tool_calls(message):
    calls = tool_calls_from(message)
    seen = set()
    # 先检查整批结构，再执行，避免发现重复 ID 前已产生部分效果。
    for call in calls:
        if not isinstance(call, dict):
            raise ProtocolError("调用项必须是对象。")
        call_id = call.get("id")
        if not isinstance(call_id, str) or not call_id or call_id in seen:
            raise ProtocolError("调用 ID 缺失或重复。")
        seen.add(call_id)
        function = call.get("function")
        if call.get("type") != "function" or not isinstance(function, dict):
            raise ProtocolError("预期 function 类型调用。")
        if not isinstance(function.get("name"), str) or not function["name"]:
            raise ProtocolError("函数名称缺失。")

    results = []
    for call in calls:
        function = call["function"]
        handler = HANDLERS.get(function["name"])
        if handler is None:
            result = error_result("UNKNOWN_TOOL", "该工具不在允许表中。")
        else:
            try:
                args = validate_arguments(function.get("arguments"))
            except ValueError as exc:
                result = error_result("INVALID_ARGUMENTS", str(exc))
            else:
                try:
                    result = handler(**args)
                except Exception as exc:
                    # 不输出异常原文，防止凭据、路径等信息进入模型上下文。
                    print(f"工具内部错误类型：{type(exc).__name__}", file=sys.stderr)
                    result = error_result("TOOL_FAILED", "工具执行失败，未取得有效结果。")
        results.append({
            "role": "tool",
            "tool_call_id": call["id"],
            "content": json.dumps(result, ensure_ascii=False, allow_nan=False),
        })
    return results


def run_example(chat):
    messages = [
        {"role": "system", "content": "按工具结果回答，错误不能说成成功。全部记录为虚构教学数据。"},
        {"role": "user", "content": "请查询 paper-001 与 paper-002 的标题和状态。"},
    ]
    first = chat(copy.deepcopy(messages), "auto")
    messages.append(first)
    if tool_calls_from(first):
        messages.extend(execute_tool_calls(first))
        # 本章只执行一批工具请求；后续章节再实现通用循环。
        final = chat(copy.deepcopy(messages), "none")
        if tool_calls_from(final):
            raise ProtocolError("总结阶段仍返回工具请求，已停止，不继续执行。")
        messages.append(final)
    if not isinstance(messages[-1].get("content"), str) or not messages[-1]["content"].strip():
        raise ProtocolError("没有得到有效的文本回答。")
    return messages


def offline_chat(messages, tool_choice):
    if tool_choice == "auto":
        return {
            "role": "assistant", "content": None,
            "tool_calls": [
                {"id": f"call_demo_{i}", "type": "function", "function": {
                    "name": "get_paper_record",
                    "arguments": json.dumps({"paper_id": paper_id}),
                }}
                for i, paper_id in enumerate(("paper-001", "paper-002"), 1)
            ],
        }
    lines = []
    for message in messages:
        if message["role"] != "tool":
            continue
        result = json.loads(message["content"])
        if result["ok"]:
            data = result["data"]
            lines.append(f"{data['paper_id']}：{data['title']}，{data['status']}")
        else:
            lines.append(f"查询失败：{result['error']['code']}")
    return {"role": "assistant", "content": "[模拟模型总结]\n" + "\n".join(lines)}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 不把带授权头的请求自动转发到重定向地址。
        return None


def qwen_chat(messages, tool_choice):
    names = ("DASHSCOPE_API_KEY", "QWEN_BASE_URL", "QWEN_MODEL")
    if any(not os.environ.get(name) for name in names):
        raise ValueError("真实调用需要设置 DASHSCOPE_API_KEY、QWEN_BASE_URL 和 QWEN_MODEL。")
    key, base_url, model = (os.environ[name] for name in names)
    url = urlsplit(base_url)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.query or url.fragment or not url.path.rstrip("/").endswith("/compatible-mode/v1")):
        raise ValueError("QWEN_BASE_URL 须为可信 HTTPS 基础地址，以 /compatible-mode/v1 结尾。")
    payload = {
        "model": model, "messages": messages, "tools": [PAPER_TOOL],
        "tool_choice": tool_choice, "stream": False, "enable_thinking": False,
    }
    request = Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ProtocolError("模型响应超过本例长度上限。")
        body = json.loads(raw)
        if not isinstance(body, dict) or not isinstance(body.get("choices"), list):
            raise ProtocolError("模型响应缺少 choices 列表。")
        choice = body["choices"][0]
        if not isinstance(choice, dict):
            raise ProtocolError("模型 choice 必须是对象。")
        if choice.get("finish_reason") not in ("stop", "tool_calls"):
            raise ProtocolError("模型响应未正常结束，不执行可能不完整的请求。")
        message = choice["message"]
        tool_calls_from(message)
        return message
    except HTTPError as exc:
        raise RuntimeError(f"模型 HTTP 请求失败（状态 {exc.code}），未自动重试。") from None
    except (URLError, TimeoutError):
        raise RuntimeError("模型网络请求失败或超时，未自动重试。") from None
    except (KeyError, IndexError, TypeError, UnicodeError, json.JSONDecodeError):
        raise ProtocolError("模型响应格式异常。") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="调用真实 Qwen API，可能产生费用")
    options = parser.parse_args()
    print("真实 Qwen 调用" if options.live else "离线教学演示：模型请求和总结均为模拟")
    try:
        history = run_example(qwen_chat if options.live else offline_chat)
    except (ValueError, RuntimeError) as exc:
        parser.exit(1, f"失败：{exc}\n")
    for message in history:
        if message["role"] == "tool":
            print(f"工具结果 {message['tool_call_id']}：{message['content']}")
    print(history[-1]["content"])
