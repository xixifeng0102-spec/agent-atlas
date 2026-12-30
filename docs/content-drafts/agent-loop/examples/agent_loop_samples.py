"""第 06 章教学示例：虚构数据、模型替身与十段演示。

全部记录为**虚构教学数据**，不是任何真实论文、数据库或模型输出。
模型替身（``CitationWalkModel`` 等）按写在本文件里的规则决定下一步，
它读取的是已经回传的工具结果，因此轨迹会随数据变化而变化；
但它是"规则"，不是"自主推理"，也不证明任何真实模型会选对工具。

运行：

    python3 docs/content-drafts/agent-loop/examples/agent_loop_samples.py
"""

import copy
import json

from agent_loop import (
    Budget,
    CancelToken,
    LOOP_LIMITS,
    ManualClock,
    Toolkit,
    build_tool_spec,
    estimate_tokens,
    ok_result,
    error_result,
    run_loop,
)


# --------------------------------------------------------------------------
# 一、虚构语料：延续第 05 章的论文记录案例，新增"引用"关系
# --------------------------------------------------------------------------

RECORDS = {
    "paper-001": {"title": "教学记录：工具选择实验", "status": "可借阅",
                  "citations": ["paper-002", "paper-007"]},
    "paper-002": {"title": "教学记录：上下文管理实验", "status": "整理中",
                  "citations": []},
    "paper-003": {"title": "教学记录：循环预算实验", "status": "可借阅",
                  "citations": []},
    "paper-004": {"title": "教学记录：终止条件实验", "status": "整理中",
                  "citations": []},
    "paper-005": {"title": "教学记录：失败反馈实验", "status": "可借阅",
                  "citations": []},
    "paper-006": {"title": "教学记录：运行记录实验", "status": "已归档",
                  "citations": []},
}
# paper-007 故意不存在：NOT_FOUND 是合法查询的业务结果，不是系统崩溃。

SYSTEM_TEXT = (
    "按工具结果回答，错误不能说成成功；只使用观察到的记录，"
    "不编造编号或状态。全部数据为虚构教学记录。"
)
TASK_TEXT = "paper-001 引用了哪些论文？其中哪些现在处于“整理中”？请列出编号与状态。"
NO_TOOL_TEXT = "get_paper_record 这个工具能做什么？"


# --------------------------------------------------------------------------
# 二、工具：声明与实现同源；写操作只进隔离内存，不碰任何真实数据
# --------------------------------------------------------------------------

PAPER_ID_RULE = {
    "type": "string",
    "pattern": "paper-[0-9]{3}",
    "description": "用户提供的论文编号，例如 paper-001",
}


def build_specs():
    return [
        build_tool_spec(
            "get_paper_record",
            "按已知 paper_id 查询虚构的教学论文记录（标题与状态）。"
            "只读，不搜索主题、不下载全文；缺少编号时不要编造编号。",
            {"paper_id": PAPER_ID_RULE},
            required=("paper_id",),
        ),
        build_tool_spec(
            "list_citations",
            "按已知 paper_id 返回该虚构记录列出的被引论文编号列表。只读。",
            {"paper_id": PAPER_ID_RULE},
            required=("paper_id",),
        ),
        build_tool_spec(
            "mark_reviewed",
            "在隔离的内存复核表里给一条记录打上“已复核”。"
            "写入操作，仅演示副作用，不接触任何真实业务数据。",
            {"paper_id": PAPER_ID_RULE},
            required=("paper_id",),
            side_effects=True,
        ),
        build_tool_spec(
            "flaky_index",
            "演示用：内部会抛异常的只读索引工具，用于观察失败如何被回传。"
            "不需要任何参数。",
            {},
        ),
    ]


def make_toolkit(records=None, clock=None, task_text=TASK_TEXT,
                 review_latency=0.0, midflight_cancel=None,
                 raise_after_write=False, bad_receipt=False):
    """构造一个独立实例：复核表与调用计数都是本地的，互不污染。

    ``midflight_cancel``：若提供，``get_paper_record`` 会在**自己执行期间**
    把令牌标记为已取消——用来演示"正在运行的函数不会被打断，
    取消只能在下一个检查点生效"。

    ``raise_after_write``：``mark_reviewed`` 真的写进复核表**之后**才抛异常，
    用来演示"作用已发生但回执丢失"——循环不能把它推断成没写（06.6）。

    ``bad_receipt``：``flaky_index`` 返回 ``{"ok": false}`` 而没有 error 对象，
    用来演示"执行了但回执不合格"怎样被转成受控的 ``TOOL_FAILED``（06.6）。
    """
    records = records if records is not None else RECORDS
    reviewed = {}
    handlers = {}

    def get_paper_record(paper_id):
        record = records.get(paper_id)
        if record is None:
            result = error_result("NOT_FOUND", "样例库中没有该编号的记录。")
        else:
            result = ok_result({"paper_id": paper_id, "title": record["title"],
                                "status": record["status"]})
        if midflight_cancel is not None:
            midflight_cancel.cancel("用户在第一条工具执行期间点了停止")
        return result

    def list_citations(paper_id):
        record = records.get(paper_id)
        if record is None:
            return error_result("NOT_FOUND", "样例库中没有该编号的记录。")
        return ok_result({"paper_id": paper_id,
                          "citations": list(record["citations"])})

    def mark_reviewed(paper_id):
        # 先"耗时"再写入：演示慢工具的副作用不会因为随后的停止而消失。
        if clock is not None and review_latency:
            clock.advance(review_latency)
        if records.get(paper_id) is None:
            raise LookupError("复核表不接受不存在的编号")
        reviewed[paper_id] = "reviewed"
        if raise_after_write:
            raise RuntimeError("写入已提交，但回执在返回途中丢失")
        return ok_result({"paper_id": paper_id, "reviewed": True})

    def flaky_index():
        if bad_receipt:
            return {"ok": False}          # 缺 error 对象：不合格的回执
        raise RuntimeError("虚构索引不可用（不应把这段文字交给模型）")

    handlers = {
        "get_paper_record": get_paper_record,
        "list_citations": list_citations,
        "mark_reviewed": mark_reviewed,
        "flaky_index": flaky_index,
    }
    toolkit = Toolkit(
        build_specs(), handlers,
        [{"role": "system", "content": SYSTEM_TEXT},
         {"role": "user", "content": task_text}],
    )
    toolkit.reviewed = reviewed
    return toolkit


# --------------------------------------------------------------------------
# 三、替身用的观察读取：只读消息里已有的东西
# --------------------------------------------------------------------------

def read_observations(messages):
    """把 ``tool`` 结果按调用 ID 关联回它属于哪个工具与参数。

    这一步就是 06.3 讲的"关联结果"：没有请求 ID，就无法知道
    一条结果是谁返回的，也就无法据此决定下一步。
    """
    requested = {}
    for message in messages:
        for call in message.get("tool_calls") or []:
            requested[call["id"]] = (call["function"]["name"],
                                      call["function"]["arguments"])
    observations = []
    for message in messages:
        if message.get("role") != "tool":
            continue
        name, arguments = requested.get(message["tool_call_id"], (None, None))
        payload = json.loads(message["content"])
        observations.append({
            "id": message["tool_call_id"],
            "tool": name,
            "arguments": arguments,
            "ok": payload.get("ok"),
            "code": "ok" if payload.get("ok") else payload["error"]["code"],
            "data": payload.get("data") if payload.get("ok") else None,
        })
    return observations


def _usage(text, model_name="离线替身"):
    """合成用量：按字符数造一个可复现的数字，不是任何真实计费结果。"""
    input_tokens = 40 + sum(len(json.dumps(m, ensure_ascii=False)) for m in text)
    output_tokens = max(8, len(text) // 3)
    return {"input_tokens": input_tokens, "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens}


# --------------------------------------------------------------------------
# 四、模型替身：规则化策略，观察决定下一步
# --------------------------------------------------------------------------

class CitationWalkModel:
    """按可见观察决定下一步的替身；``name`` 只用于运行记录显示。

    规则（写在代码里，可逐条核对）：

    1. ``unknown_first``：第一轮先请求一个不存在的工具 ``delete_paper``，
       看到 ``UNKNOWN_TOOL`` 后改用正确工具——演示"可纠正的失败"。
    2. 还没有 ``paper-001`` 的引用列表观察 → 请求 ``list_citations``。
    3. 引用里有尚未成功取到记录的编号 → 一次请求 ``get_paper_record``
       （多个编号 = 单轮多个请求，靠调用 ID 分别对应）。
    4. ``repeat_stuck``：看到 ``NOT_FOUND`` 后原样再发一次同一请求
       ——演示"重复且没有新证据"。
    5. ``mark_at_end``：全部取完后写一次 ``mark_reviewed``（隔离内存写）。
    6. 其余情况：只依据观察到的状态生成最终文本，不编造。
    """

    def __init__(self, root="paper-001", *, unknown_first=False,
                 repeat_stuck=False, mark_at_end=False, all_at_once=False,
                 broken_first=False, usage_mode="provider",
                 cancel_after_turn=None, cancel_token=None,
                 slow_turn_seconds=0.0, clock=None, max_requests=8):
        self.root = root
        self.unknown_first = unknown_first
        self.repeat_stuck = repeat_stuck
        self.mark_at_end = mark_at_end
        self.all_at_once = all_at_once
        self.broken_first = broken_first
        self.usage_mode = usage_mode
        self.cancel_after_turn = cancel_after_turn
        self.cancel_token = cancel_token
        self.slow_turn_seconds = slow_turn_seconds
        self.clock = clock
        self.max_requests = max_requests
        self.turns = 0
        self.name = "CitationWalkModel"

    def _reply(self, content, calls):
        self.turns += 1
        if self.slow_turn_seconds and self.clock is not None:
            # 模型调用本身也可能很慢：替身用推进时钟来表示，不 sleep。
            self.clock.advance(self.slow_turn_seconds)
        if (self.cancel_token is not None and self.cancel_after_turn is not None
                and self.turns >= self.cancel_after_turn):
            self.cancel_token.cancel(f"替身在第 {self.turns} 次响应后标记取消")
        turn = {"role": "assistant", "content": content,
                "tool_calls": calls or None}
        if self.usage_mode == "provider":
            turn["usage"] = _usage((content or "") + str(calls))
        return turn

    def chat(self, messages, tools):
        observations = read_observations(messages)
        by_tool = {}
        for obs in observations:
            by_tool.setdefault(obs["tool"], []).append(obs)

        def call(name, arguments, index):
            return {"id": f"call_s{self.turns + 1}_{index}", "type": "function",
                    "function": {"name": name,
                                 "arguments": json.dumps(arguments, ensure_ascii=False)}}

        # 规则 1：先犯一个可纠正的错（未知工具 / 抛异常的索引）。
        if self.unknown_first and not by_tool.get("list_citations"):
            if not by_tool.get("delete_paper") and not any(
                    o["code"] == "UNKNOWN_TOOL" for o in observations):
                return self._reply("我先试着删除一条记录。",
                                   [call("delete_paper", {"paper_id": self.root}, 1)])
        if self.broken_first:
            broken = [o for o in observations if o["tool"] == "flaky_index"]
            if not broken:
                return self._reply("先试一次索引。", [call("flaky_index", {}, 1)])
            # 规则 4 的变体：失败后原样再来一次，没有任何新证据
            return self._reply("再试一次同一个索引。",
                               [call("flaky_index", {}, 1)])

        # 规则 2：还没有引用列表 → 去取。
        list_obs = [o for o in by_tool.get("list_citations", [])
                    if o["ok"] and o["data"]["paper_id"] == self.root]
        if not list_obs:
            if any(o["code"] == "NOT_FOUND" for o in observations):
                # 根记录本身不存在：不继续编造，直接交还用户
                return self._reply(
                    f"未能在样例库中找到 {self.root}，无法列出引用；"
                    "需要你确认编号。", [])
            return self._reply("先查它引用了哪些编号。",
                               [call("list_citations", {"paper_id": self.root}, 1)])

        citations = list_obs[-1]["data"]["citations"]
        handled = _handled(by_tool)  # 成功取到 + 明确 NOT_FOUND 的编号

        # 规则 4：NOT_FOUND 后原样重发同一请求（演示无进展停止）。
        failed_ids = _failed_ids(by_tool)
        if self.repeat_stuck and failed_ids:
            return self._reply(f"再查一次同一个编号 {failed_ids[0]}。",
                               [call("get_paper_record",
                                     {"paper_id": failed_ids[0]}, 1)])

        # 规则 3：逐个补齐还没处理完的记录（一条或多条）。
        pending = [c for c in citations if c not in handled]
        if pending:
            batch = pending if self.all_at_once else pending[:2]
            batch = batch[: self.max_requests]
            calls = [call("get_paper_record", {"paper_id": c}, i + 1)
                     for i, c in enumerate(batch)]
            return self._reply("这些引用还没查到：" + "、".join(batch), calls)

        # 规则 5：收尾写一次复核标记（隔离内存）。
        if self.mark_at_end:
            marked = [o for o in by_tool.get("mark_reviewed", []) if o["ok"]]
            if not marked:
                target = citations[0] if citations else self.root
                return self._reply(f"把 {target} 标记为已复核。",
                                   [call("mark_reviewed", {"paper_id": target}, 1)])

        # 规则 6：只用观察到的内容作答。
        return self._reply(_final_text(self.root, citations, by_tool), [])


def _fetched(by_tool):
    return {o["data"]["paper_id"] for o in by_tool.get("get_paper_record", [])
            if o["ok"]}


def _failed_ids(by_tool):
    return sorted({json.loads(o["arguments"])["paper_id"]
                   for o in by_tool.get("get_paper_record", [])
                   if o["code"] == "NOT_FOUND"})


def _handled(by_tool):
    """已经给出结论的编号：成功取到，或明确回复 NOT_FOUND。"""
    return _fetched(by_tool) | set(_failed_ids(by_tool))


def _status_of(by_tool, paper_id):
    for obs in by_tool.get("get_paper_record", []):
        if obs["ok"] and obs["data"]["paper_id"] == paper_id:
            return obs["data"]["status"]
    return None


def _final_text(root, citations, by_tool):
    lines = [f"{root} 的引用：{'、'.join(citations) if citations else '（没有引用）'}"]
    in_progress = []
    for paper_id in citations:
        status = _status_of(by_tool, paper_id)
        if status is None:
            lines.append(f"{paper_id}：未取得记录（NOT_FOUND）")
            continue
        lines.append(f"{paper_id}：{status}")
        if status == "整理中":
            in_progress.append(paper_id)
    lines.append("处于“整理中”的编号：" + ("、".join(in_progress) if in_progress else "无"))
    return "[离线替身回答，仅依据上面的工具结果]\n" + "\n".join(lines)


class NoToolModel:
    """第一步就直接回答：不调用工具也是正常分支（05.2 已确立）。"""

    name = "NoToolModel"

    def __init__(self, usage_mode="provider"):
        self.usage_mode = usage_mode
        self.turns = 0

    def chat(self, messages, tools):
        self.turns += 1
        turn = {"role": "assistant", "content": (
            "[离线替身回答] get_paper_record 按 paper_id 返回虚构记录的标题与状态，"
            "只读，不能按主题搜索。"), "tool_calls": None}
        if self.usage_mode == "provider":
            turn["usage"] = _usage(turn["content"])
        return turn


# --------------------------------------------------------------------------
# 五、十段演示
# --------------------------------------------------------------------------

def _show(title):
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


def _brief_remaining(remaining):
    parts = [f"回合 {remaining['steps']}", f"模型 {remaining['model_calls']}",
             f"工具 {remaining['tool_calls']}"]
    if remaining["tokens"] is not None:
        parts.append(f"token {remaining['tokens']}")
    if remaining["deadline_at"] is not None:
        parts.append(f"截止@{remaining['deadline_at']}s")
    return " | ".join(parts)


def _estimated(result):
    """把消息文本按字节粗估成 token，只为看量级趋势（不是任何真实用量）。"""
    total = 0
    for message in result.messages:
        content = message.get("content")
        if isinstance(content, str):
            total += estimate_tokens(content)
        for call in message.get("tool_calls") or []:
            total += estimate_tokens(call["function"]["arguments"])
    return total


def _report(result, toolkit):
    print(f"停止原因 = {result.stop_reason} | 完成 = {result.completed}")
    print(f"说明：{result.detail}")
    print(f"模型调用 {result.model_calls} 次 | 工具执行 {result.tool_calls_executed} 次"
          f" | 回合 {result.budget.steps}")
    print(f"token 记账来源分布 = {result.tokens()}")
    ids = result.tool_call_ids()
    print(f"请求/结果对应：请求 {ids['requested']} 条，回传 {ids['returned']} 条，"
          f"逐一对应 = {ids['matched']}，悬空 = {ids['missing']}")
    if result.pending_side_effects:
        print(f"停止时已产生的作用（不能被停止标志撤销）：{result.pending_side_effects}")
        if result.unknown_side_effects:
            print("  「结果未知」＝已发起但回执不可信：既不确认写入，也不假设没写入。")
    print(result.record.table())
    for note in result.record.notes:
        print(f"  记录：{note}")
    if toolkit.count_of("mark_reviewed"):
        print(f"  隔离复核表实际内容 = {toolkit.reviewed}")
    if result.answer:
        print(f"最终回答：\n{result.answer}")


def demo_1_normal():
    _show("① 正常完成：两次模型调用之外的多步循环，单轮两个请求")
    clock = ManualClock()
    toolkit = make_toolkit(clock=clock)
    model = CitationWalkModel(clock=clock)
    result = run_loop(model.chat, toolkit, Budget(max_steps=6, max_tool_calls=8), clock)
    _report(result, toolkit)


def demo_2_observation_changes_path():
    _show("② 观察决定下一步：换成没有引用的根记录，轨迹更短")
    records = copy.deepcopy(RECORDS)
    records["paper-001"]["citations"] = []
    toolkit = make_toolkit(records=records)
    model = CitationWalkModel()
    result = run_loop(model.chat, toolkit, Budget())
    _report(result, toolkit)
    print("对照①：同一套规则，因为引用列表为空，不再发出 get_paper_record 请求。")


def demo_3_no_tool():
    _show("③ 不需要工具的回答：零工具调用也算正常完成")
    toolkit = make_toolkit(task_text=NO_TOOL_TEXT)
    result = run_loop(NoToolModel().chat, toolkit, Budget())
    _report(result, toolkit)
    print(f"工具实际调用次数 = {toolkit.count_of()}")


def demo_4_unknown_then_fix():
    _show("④ 未知工具 → 纠正：错误可修时循环还能走完")
    toolkit = make_toolkit()
    model = CitationWalkModel(unknown_first=True)
    result = run_loop(model.chat, toolkit, Budget(max_steps=8))
    _report(result, toolkit)


def demo_5_no_progress():
    _show("⑤ 重复且无新证据：同一读请求第二次出现即停止")
    toolkit = make_toolkit()
    model = CitationWalkModel(repeat_stuck=True)
    result = run_loop(model.chat, toolkit, Budget(max_steps=8, max_tool_calls=12))
    _report(result, toolkit)
    print("说明：paper-007 不存在，替身原样重发同一请求；"
          "循环不再执行它，而是以 repeated_no_progress 停止。")
    print(f"对照①：同一份语料、同一套规则，只是替身重复了一次，"
          f"结果从 final_answer 变成 repeated_no_progress。")


def demo_6_tool_exception():
    _show("⑥ 工具内部异常与坏回执：都转成 TOOL_FAILED，重复第二次即停止")
    toolkit = make_toolkit()
    model = CitationWalkModel(broken_first=True)
    result = run_loop(model.chat, toolkit, Budget(max_steps=8))
    _report(result, toolkit)
    print("异常原文只进本地标准错误，不进入模型上下文（沿用 05.4 的做法）。")

    # 坏回执：函数返回了 {"ok": false} 而没有 error 对象。执行确实发生了，
    # 但拿不到可用结果——同样转成 TOOL_FAILED，循环不因此崩溃。
    toolkit_bad = make_toolkit(bad_receipt=True)
    bad = run_loop(CitationWalkModel(broken_first=True).chat, toolkit_bad,
                   Budget(max_steps=8))
    print("\n[执行了，但回执不合格] 停止原因 =", bad.stop_reason,
          "| 工具执行 =", bad.tool_calls_executed)
    print(bad.record.table())
    ids = bad.tool_call_ids()
    print(f"  请求 {ids['requested']} / 回传 {ids['returned']} / 悬空 {ids['missing']}")
    print("  → 回执不合格与函数抛异常归同一类：这一次执行没有产出可用结果，"
          "错误文本不进消息表。")


def demo_7_budget_boundaries():
    _show("⑦ 预算边界：零预算 / 只够一个回合 / 只够一次执行 / 单轮请求超限")
    for label, budget in (
        ("零模型调用预算", Budget(max_model_calls=0)),
        ("只够一个回合", Budget(max_steps=1, max_model_calls=8)),
        ("只够一次工具执行", Budget(max_steps=8, max_tool_calls=1)),
    ):
        toolkit = make_toolkit()
        result = run_loop(CitationWalkModel().chat, toolkit, budget)
        print(f"\n[{label}] 停止原因={result.stop_reason}"
              f" | 模型调用={result.model_calls} | 工具执行={result.tool_calls_executed}"
              f" | 回合={result.budget.steps}")
        print(f"  剩余={_brief_remaining(result.budget.remaining())}")
        print(f"  工具实际调用记录={toolkit.calls}")
        ids = result.tool_call_ids()
        print(f"  请求 {ids['requested']} / 回传 {ids['returned']} / 悬空 {ids['missing']}")

    records = copy.deepcopy(RECORDS)
    records["paper-001"]["citations"] = ["paper-002", "paper-003", "paper-004",
                                         "paper-005", "paper-006"]
    toolkit = make_toolkit(records=records)
    result = run_loop(CitationWalkModel(all_at_once=True).chat, toolkit,
                      Budget(max_steps=8, max_tool_calls=20), max_calls_per_turn=2)
    print(f"\n[单轮上限 2 条] 停止原因={result.stop_reason}"
          f" | 工具执行={result.tool_calls_executed} 次（其余被拒绝但有对应结果消息）")
    print(result.record.table())
    ids = result.tool_call_ids()
    print(f"  请求 {ids['requested']} / 回传 {ids['returned']} / 悬空 {ids['missing']}")


def demo_8_token_budget():
    _show("⑧ token 预算：合成用量、粗估与“缺少用量不能按 0 记账”")
    # 上限设得中等：第一个回合还能做，第二个回合的用量把账打超，
    # 于是那一回合的工具请求一条条被拒绝——不会"再偷偷执行一步"。
    toolkit = make_toolkit()
    result = run_loop(CitationWalkModel().chat, toolkit,
                      Budget(max_steps=8, max_total_tokens=900))
    _report(result, toolkit)
    print(f"  账上 token（来自替身响应里的合成 usage）= {result.budget.tokens_total}，"
          f"上限 900；本地粗估合计 = {_estimated(result)}（只是量级，不是账单）")
    print("  注意：用量只有在模型返回之后才拿得到，所以 token 预算是"
          "**事前可挡、事后才记**——第二次模型调用把账打超，"
          "该回合里的工具请求就全部不再执行。")

    toolkit = make_toolkit()
    tight = run_loop(CitationWalkModel().chat, toolkit,
                     Budget(max_steps=8, max_total_tokens=120))
    print(f"\n[上限低于第一次用量] 停止原因={tight.stop_reason}"
          f" | 模型调用={tight.model_calls} | 工具执行={tight.tool_calls_executed}"
          f" | 账上={tight.budget.tokens_total}")
    print("  → 一次调用就已经超出：预算检查在任何工具执行之前把请求挡下。")

    toolkit = make_toolkit()
    missing = run_loop(CitationWalkModel(usage_mode="missing").chat, toolkit,
                       Budget(max_steps=8, max_total_tokens=900))
    print(f"\n[缺用量 + 有 token 上限] 停止原因={missing.stop_reason}"
          f" | 用量缺失调用数={missing.tokens()['missing']}")
    print("  → 没有用量就无法证明没超预算；示例选择停止，而不是按 0 记账。")

    toolkit = make_toolkit()
    loose = run_loop(CitationWalkModel(usage_mode="missing").chat, toolkit,
                     Budget(max_steps=8))
    print(f"[缺用量 + 无 token 上限] 停止原因={loose.stop_reason}"
          f" | 用量缺失调用数={loose.tokens()['missing']}"
          f" | 本地粗估合计={_estimated(loose)}")
    print("  → 粗估只能看量级趋势，不能当账单；正文 06.5 给出三种来源的区分表。")


def demo_9_deadline_with_effect():
    _show("⑨ 截止时间：慢写工具已经完成，停止不能撤销它")
    clock = ManualClock()
    toolkit = make_toolkit(clock=clock, review_latency=40.0)
    model = CitationWalkModel(mark_at_end=True, clock=clock)
    result = run_loop(model.chat, toolkit,
                      Budget(max_steps=8, wall_clock_seconds=30.0), clock)
    _report(result, toolkit)
    print(f"  时钟当前 = {clock.now()}s，截止 = 30s（时长从循环入口起算）；"
          f"复核表里已经写入的编号 = {sorted(toolkit.reviewed)}")

    # 写入真的进了复核表，但回执在路上丢了：这时"失败"证明不了"没写"。
    toolkit2 = make_toolkit(raise_after_write=True)
    lost = run_loop(CitationWalkModel(mark_at_end=True).chat, toolkit2,
                    Budget(max_steps=8))
    print("\n[写入已提交，回执丢失] 停止原因 =", lost.stop_reason,
          "| 复核表实际内容 =", toolkit2.reviewed)
    print(f"  确认成功的作用 = {lost.confirmed_side_effects}")
    print(f"  结果未知的活动 = {lost.unknown_side_effects}")
    print(f"  一行式清单 = {lost.pending_side_effects}")
    ids = lost.tool_call_ids()
    print(f"  请求 {ids['requested']} / 回传 {ids['returned']} / 悬空 {ids['missing']}")
    print(lost.record.table())
    print("  → 这条作用记成\"结果未知\"而不是消失；替身再发同一条写请求时，"
          "仍然按重复写拒绝（06.6）。")

    # 截止时间在模型调用期间越过：返回的那条文本不再被接纳为完成。
    records = copy.deepcopy(RECORDS)
    records["paper-001"]["citations"] = []
    clock3 = ManualClock()
    toolkit3 = make_toolkit(records=records, clock=clock3)
    late = run_loop(CitationWalkModel(clock=clock3, slow_turn_seconds=20.0).chat,
                    toolkit3, Budget(max_steps=8, wall_clock_seconds=30.0), clock3)
    print("\n[模型调用期间越过截止] 停止原因 =", late.stop_reason,
          "| 完成 =", late.completed)
    print(f"  时钟 = {clock3.now()}s，截止@{late.budget.deadline}s")
    print(f"  保留下来供检查的文本 = {late.answer!r}")
    print("  → 已经拿到的回答不会因此消失，但它不算\"正常完成\"（06.5 的接纳策略）。")


def demo_10_cancel_checkpoints():
    _show("⑩ 取消：只在检查点生效，批内剩余请求拒绝但仍回传")
    cancel = CancelToken()
    toolkit = make_toolkit()
    model = CitationWalkModel(cancel_token=cancel, cancel_after_turn=2)
    result = run_loop(model.chat, toolkit, Budget(max_steps=8), cancel=cancel)
    _report(result, toolkit)
    print("  取消发生在“下一条工具请求之前”这个检查点；"
          "已经执行完的工具不会重做，也不会被撤销。")

    # 取消发生在第一条工具**正在执行**的时候：它照样跑完并返回结果，
    # 第二条只能在下一个检查点被拒绝——一个标志打断不了正在运行的函数。
    cancel2 = CancelToken()
    toolkit2 = make_toolkit(midflight_cancel=cancel2)
    result2 = run_loop(CitationWalkModel().chat, toolkit2,
                       Budget(max_steps=8), cancel=cancel2)
    print("\n[工具执行期间点停止] 停止原因 =", result2.stop_reason)
    print(result2.record.table())
    ids = result2.tool_call_ids()
    print(f"  请求 {ids['requested']} / 回传 {ids['returned']} / 悬空 {ids['missing']}")
    print(f"  工具实际执行 = {toolkit2.calls}")

    # 取消发生在**模型正在生成最后一条回答**的时候：返回时令牌已经置位。
    # 打断不了这次调用，但这条文本不再被接纳成"正常完成"（06.5 接纳策略）。
    cancel3 = CancelToken()
    toolkit3 = make_toolkit()
    result3 = run_loop(CitationWalkModel(cancel_token=cancel3,
                                         cancel_after_turn=3).chat,
                       toolkit3, Budget(max_steps=8), cancel=cancel3)
    print("\n[模型调用期间点停止，返回的是最终回答] 停止原因 =", result3.stop_reason,
          "| 完成 =", result3.completed)
    print(f"  说明：{result3.detail}")
    print(f"  保留下来供检查的文本首行 = "
          f"{(result3.answer or '').splitlines()[0] if result3.answer else None}")


DEMOSTS = (
    ("① 正常完成", demo_1_normal),
    ("② 观察决定下一步", demo_2_observation_changes_path),
    ("③ 不需要工具", demo_3_no_tool),
    ("④ 未知工具后纠正", demo_4_unknown_then_fix),
    ("⑤ 重复无进展", demo_5_no_progress),
    ("⑥ 工具内部异常", demo_6_tool_exception),
    ("⑦ 预算边界", demo_7_budget_boundaries),
    ("⑧ token 预算", demo_8_token_budget),
    ("⑨ 截止时间与副作用", demo_9_deadline_with_effect),
    ("⑩ 取消检查点", demo_10_cancel_checkpoints),
)


if __name__ == "__main__":
    print("离线教学演示：模型入口是规则化替身，工具执行、校验、预算与停止判断是真实代码")
    print(f"循环上限：单轮最多 {LOOP_LIMITS['max_calls_per_turn']} 条请求，"
          f"消息表上限 {LOOP_LIMITS['max_messages']} 条")
    for _, demo in DEMOSTS:
        demo()
    print("\n全部演示结束：没有发送任何网络请求，没有调用任何模型。")
