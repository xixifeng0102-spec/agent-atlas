"""第 07 章教学示例：虚构数据、规则化模型替身与十段演示。

全部记录为**虚构教学数据**，延续第 05／06 章的论文记录案例，不是任何真实论文、
数据库或模型输出。替身（``RuleClassifier``、``EvidenceFetcher`` 等）按写在本文件里的
规则给出结果，这叫**可核对的策略**，不叫自主推理，也不证明任何真实模型会分类正确。

贯穿案例是"论文复核流水线"：状态机管一条记录的生命周期，四种工作流模式各自
解决流水线里的一类子问题。演示①把路由＋并行取证＋状态机串起来，其余演示单独放大一个机制。

运行：

    python3 docs/content-drafts/state-machines-workflows/examples/workflow_samples.py
"""

import json
import sys

from state_machine import (
    AmbiguousTransition,
    IllegalTransition,
    StateMachine,
    TableError,
    TerminalState,
    Transition,
)
from workflow_patterns import (
    KIND_CODE,
    KIND_MODEL,
    StepLedger,
    error_result,
    evaluate_optimize,
    ok_result,
    orchestrate,
    parallel_section,
    parallel_vote,
    route,
)


# --------------------------------------------------------------------------
# 一、虚构语料：与第 06 章同一批记录，paper-007 仍然故意不存在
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

TASK_TEXT = ("复核 paper-001：先按状态分流，再把它引用的每篇论文的证据收齐，"
             "然后决定通过复核还是退回修正，最多修正 2 轮。")

STATUS_CATEGORY = {"可借阅": "复核", "整理中": "补证", "已归档": "归档"}
ALLOWED_CATEGORIES = ("复核", "补证")


def _deliberate(exc):
    """替身故意抛异常时，只把**类型名**写到 stderr；异常原文不进台账与结果。"""
    print(f"替身内部错误类型：{type(exc).__name__}", file=sys.stderr)
    return exc


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


# --------------------------------------------------------------------------
# 二、模型替身：全部是规则，入口都可替换成真实模型调用
# --------------------------------------------------------------------------

class RuleClassifier:
    """分类替身：只按虚构记录的状态查表。``mode`` 用来演示分类步骤失败的两种样子。"""

    def __init__(self, records=None, mode="normal"):
        self.records = records if records is not None else RECORDS
        self.mode = mode
        self.calls = []

    def __call__(self, payload):
        self.calls.append(payload)
        if self.mode == "raise":
            raise _deliberate(RuntimeError("分类替身内部故障（演示用）"))
        if self.mode == "bad_structure":
            return "复核"                      # 不是带 category 的对象
        record = self.records.get(payload.get("paper_id"))
        if record is None:
            return {"category": "缺记录"}
        return {"category": STATUS_CATEGORY.get(record["status"], "未登记状态")}


class EvidencePlanner:
    """"补证"路径的处理替身（模型步骤）：输出同样要过回执契约。"""

    def __init__(self, records=None):
        self.records = records if records is not None else RECORDS
        self.calls = []

    def __call__(self, payload):
        self.calls.append(payload)
        record = self.records.get(payload.get("paper_id"))
        if record is None:
            return error_result("NOT_FOUND", f"虚构语料里没有 {payload.get('paper_id')}。")
        return ok_result({"category": "补证", "required": list(record["citations"]),
                          "note": "整理中：替身建议先补齐引用证据"})


def make_handlers(records=None):
    """两条预定义路径：一条由代码直接查记录，一条交给模型替身。"""
    records = records if records is not None else RECORDS

    def review_handler(payload):
        record = records.get(payload.get("paper_id"))
        if record is None:
            return error_result("NOT_FOUND", f"虚构语料里没有 {payload.get('paper_id')}。")
        return ok_result({"category": "复核", "required": list(record["citations"]),
                          "note": "引用清单直接来自记录，代码可核对"})

    return {"复核": review_handler, "补证": EvidencePlanner(records)}


HANDLER_KINDS = {"复核": KIND_CODE, "补证": KIND_MODEL}


class EvidenceFetcher:
    """取证替身：查得到就回成功回执，查不到回 ``NOT_FOUND``（业务结果，不是崩溃）。

    ``raise_on``／``bad_receipt_on`` 用来演示"执行了但没取得有效回执"的两种样子。
    """

    def __init__(self, records=None, raise_on=(), bad_receipt_on=()):
        self.records = records if records is not None else RECORDS
        self.raise_on = tuple(raise_on)
        self.bad_receipt_on = tuple(bad_receipt_on)
        self.calls = []

    def __call__(self, subtask):
        paper_id = subtask["id"]
        self.calls.append(paper_id)
        if paper_id in self.raise_on:
            raise _deliberate(RuntimeError("取证替身内部故障（演示用）"))
        if paper_id in self.bad_receipt_on:
            return {"ok": True}                # 成功信封缺 data 字段
        record = self.records.get(paper_id)
        if record is None:
            return error_result("NOT_FOUND", f"虚构语料里没有 {paper_id}。")
        return ok_result({"paper_id": paper_id, "title": record["title"],
                          "status": record["status"]})


def merge_evidence(results):
    """汇合是**代码步骤**：按 id 收齐每份回执，失败结果也保留，不丢弃、不补写。"""
    return {item["id"]: item["result"] for item in results}


class ScriptedVotes:
    """投票替身：按写死的标签序列回答，用来演示计票规则而不是模型判断力。"""

    def __init__(self, labels):
        self.labels = tuple(labels)
        self.calls = []

    def __call__(self, task):
        index = len(self.calls)
        self.calls.append(task)
        return ok_result(self.labels[index % len(self.labels)])


def borrowable_label(paper_id):
    """虚构语料自带的事实，用来对照投票结果——真实系统里这种对照往往拿不到。"""
    record = RECORDS.get(paper_id)
    if record is None:
        return "查无此记录"
    return "能借阅" if record["status"] == "可借阅" else "不能借阅"


class RulePlanner:
    """编排替身：给出子任务计划。``mode`` 演示计划不合格的几种样子。"""

    def __init__(self, ids=("paper-001", "paper-002", "paper-007"), mode="normal"):
        self.ids = tuple(ids)
        self.mode = mode
        self.calls = []

    def __call__(self, goal):
        self.calls.append(goal)
        if self.mode == "raise":
            raise _deliberate(RuntimeError("计划替身内部故障（演示用）"))
        if self.mode == "empty":
            return {"subtasks": []}
        if self.mode == "bad_fields":
            return {"subtasks": [{"id": "paper-002", "instruction": "核对状态"},
                                 {"id": "paper-002", "instruction": "核对引用"}]}
        return {"subtasks": [{"id": i, "instruction": f"核对 {i} 的状态与引用"}
                             for i in self.ids]}


class RuleWorker:
    """worker 替身：执行一条子任务指令，查不到就回 ``NOT_FOUND``。"""

    def __init__(self, records=None, raise_on=()):
        self.records = records if records is not None else RECORDS
        self.raise_on = tuple(raise_on)
        self.calls = []

    def __call__(self, subtask):
        paper_id = subtask["id"]
        self.calls.append(paper_id)
        if paper_id in self.raise_on:
            raise _deliberate(RuntimeError("worker 替身内部故障（演示用）"))
        record = self.records.get(paper_id)
        if record is None:
            return error_result("NOT_FOUND", f"虚构语料里没有 {paper_id}。")
        return ok_result({"paper_id": paper_id, "status": record["status"],
                          "citations": list(record["citations"])})


class RuleSynthesizer:
    """综合替身：只使用已经收齐的回执，缺失的编号如实列出。"""

    def __init__(self, mode="normal"):
        self.mode = mode
        self.calls = []

    def __call__(self, results):
        self.calls.append(results)
        if self.mode == "bad_receipt":
            return {"ok": True}                # 成功信封缺 data 字段
        collected = [r["id"] for r in results if r["result"].get("ok")]
        missing = [r["id"] for r in results if not r["result"].get("ok")]
        return ok_result({"collected": collected, "missing": missing,
                          "note": "综合只使用收齐的回执，不补写缺失内容"})


DRAFT_FIELDS = ("paper_id", "status", "evidence_ids", "conclusion")


def missing_fields(draft):
    """独立于生成者与评估者的代码判据：四个字段都要有非空值。"""
    return tuple(f for f in DRAFT_FIELDS if not draft.get(f))


class RuleGenerator:
    """生成替身：第一稿故意漏掉 ``evidence_ids``，只有被点名缺口才补上。"""

    def __init__(self, records=None, paper_id="paper-001", ignore_feedback=False):
        self.records = records if records is not None else RECORDS
        self.paper_id = paper_id
        self.ignore_feedback = ignore_feedback
        self.calls = []

    def __call__(self, task, feedback):
        self.calls.append(tuple(feedback))
        record = self.records[self.paper_id]
        draft = {"paper_id": self.paper_id, "status": record["status"],
                 "conclusion": "待复核人确认"}
        if not self.ignore_feedback and any("evidence_ids" in gap for gap in feedback):
            draft["evidence_ids"] = list(record["citations"])
        return ok_result(draft)


class RuleEvaluator:
    """评估替身：按写死的字段清单检查草稿，判断依据与生成者不共享。"""

    def __init__(self, mode="normal"):
        self.mode = mode
        self.calls = []

    def __call__(self, task, draft):
        self.calls.append(draft)
        if self.mode == "raise":
            raise _deliberate(RuntimeError("评估替身内部故障（演示用）"))
        if self.mode == "bad_verdict":
            return {"verdict": "maybe"}
        if self.mode == "empty_gaps":
            return {"verdict": "revise", "gaps": []}
        if self.mode == "always_revise":
            return {"verdict": "revise", "gaps": ["evidence_ids 仍缺失"]}
        gaps = [f"缺少 {field}" for field in missing_fields(draft)]
        return {"verdict": "revise" if gaps else "accept", "gaps": gaps}


def self_approve(task, draft):
    """反模式：生成者兼任评估者，无条件接受自己的稿子（演示⑩）。"""
    return {"verdict": "accept", "gaps": []}


# --------------------------------------------------------------------------
# 三、论文复核状态机：表在构造期校验，写操作只进隔离内存表
# --------------------------------------------------------------------------

STATES = ("intake", "routed", "evaluating", "revising",
          "reviewed", "rejected", "failed", "cancelled")
EVENTS = ("classified", "evidence_collected", "evidence_timeout", "evidence_invalid",
          "accepted", "needs_revision", "revised", "cancel")
TERMINALS = ("reviewed", "rejected", "failed", "cancelled")
MAX_REVISIONS = 2


class ReviewTable:
    """隔离的内存复核表：本章唯一的写操作落点，不接触任何真实业务数据。"""

    def __init__(self):
        self.rows = {}
        self.writes = []

    def write(self, paper_id, payload):
        self.writes.append(paper_id)
        self.rows[paper_id] = payload


def _category_allowed(context, payload):
    return (payload or {}).get("category") in ALLOWED_CATEGORIES


def _category_unknown(context, payload):
    return (payload or {}).get("category") not in ALLOWED_CATEGORIES


def _evidence_complete(context, payload):
    required = context.get("required_evidence") or ()
    return bool(required) and set(required) <= set(context.get("evidence") or {})


def _revision_left(context, payload):
    return context["iterations"] < context["max_revisions"]


def _revision_spent(context, payload):
    return context["iterations"] >= context["max_revisions"]


def build_transitions(write_review, remember_category, count_revision):
    """转移表：同一 (状态, 事件) 要么一条无条件行，要么若干互斥守卫行。"""
    return [
        Transition("intake", "classified", "routed", guard=_category_allowed,
                   action=remember_category, note="类别在允许表内，进入取证"),
        Transition("intake", "classified", "rejected", guard=_category_unknown,
                   note="类别不在允许表，显式退回而不是静默默认"),
        Transition("intake", "cancel", "cancelled", note="用户在分流前取消"),
        Transition("routed", "evidence_collected", "evaluating", guard=_evidence_complete,
                   note="要求的证据全部有结果（含失败结果）才进入评估"),
        Transition("routed", "evidence_timeout", "failed", note="证据没等齐，显式失败"),
        Transition("routed", "evidence_invalid", "failed", note="取证清单无效，显式失败"),
        Transition("routed", "cancel", "cancelled", note="用户在取证期间取消"),
        Transition("evaluating", "accepted", "reviewed", action=write_review,
                   note="通过复核：唯一一次写入隔离复核表"),
        Transition("evaluating", "needs_revision", "revising", guard=_revision_left,
                   note="还有修正额度，退回修正"),
        Transition("evaluating", "needs_revision", "failed", guard=_revision_spent,
                   note="修正预算耗尽，显式失败而不是无限循环"),
        Transition("evaluating", "cancel", "cancelled", note="用户在评估期间取消"),
        Transition("revising", "revised", "evaluating", action=count_revision,
                   note="修正完成回到评估，计数加一"),
        Transition("revising", "cancel", "cancelled", note="用户在修正期间取消"),
    ]


def make_machine(paper_id="paper-001", required=None, max_revisions=MAX_REVISIONS,
                 records=None):
    """造一台独立状态机：上下文、复核表、写入计数都是本地的，互不污染。"""
    records = records if records is not None else RECORDS
    table = ReviewTable()
    required = tuple(required if required is not None else records[paper_id]["citations"])
    context = {
        "paper_id": paper_id,
        "required_evidence": required,
        "evidence": {},
        "iterations": 0,
        "max_revisions": max_revisions,
        "category": None,
        "hook_log": [],
    }

    def hook(kind, name):
        def run(ctx):
            ctx["hook_log"].append(f"{kind}:{name}")
        return run

    def remember_category(ctx, payload):
        ctx["hook_log"].append("action:remember_category")
        ctx["category"] = payload["category"]

    def count_revision(ctx, payload):
        ctx["hook_log"].append("action:count_revision")
        ctx["iterations"] += 1

    def write_review(ctx, payload):
        ctx["hook_log"].append("action:write_review")
        table.write(ctx["paper_id"], {"status": records[ctx["paper_id"]]["status"],
                                      "evidence": sorted(ctx["evidence"]),
                                      "iterations": ctx["iterations"]})

    machine = StateMachine(
        STATES, EVENTS,
        build_transitions(write_review, remember_category, count_revision),
        initial="intake", terminals=TERMINALS, context=context,
        on_enter={s: hook("enter", s) for s in STATES},
        on_exit={s: hook("exit", s) for s in STATES},
    )
    return machine, table


def table_text():
    machine, _ = make_machine()
    lines = []
    for row in machine.transitions:
        guard = "［守卫］" if row.guard is not None else ""
        action = "［动作］" if row.action is not None else ""
        lines.append(f"  {row.state} --{row.event}{guard}{action}--> {row.target}｜{row.note}")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# 四、打印helpers
# --------------------------------------------------------------------------

def _show(title):
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


def _machine_report(machine, table=None):
    summary = machine.summary()
    print(f"状态 = {summary['state']} | 结束 = {summary['finished']}"
          f" | 转移 {summary['transitions']} 次 | 拒绝 {summary['refusals']} 次")
    print("状态路径 = " + " → ".join(("intake",) + tuple(summary["path"])))
    for entry in machine.trace():
        if entry["kind"] == "transition":
            print(f"  {entry['step']:>2}. {entry['before']} --{entry['event']}-->"
                  f" {entry['after']}｜{entry['note']}")
        elif entry["kind"] == "refused":
            print(f"  {entry['step']:>2}. 拒绝：{entry['reason']}（状态仍是 {entry['state']}）")
    if table is not None:
        print(f"隔离复核表写入次数 = {len(table.writes)}｜内容 = {_json(table.rows)}")


def _ledger_report(result):
    print(f"模式 = {result.pattern} | 停止原因 = {result.stop_reason}"
          f" | 完成 = {result.completed}")
    print(f"模型步骤 {result.model_calls} 次 | 代码步骤 {result.code_steps} 次")
    for step in result.ledger.as_list():
        mark = "ok" if step["ok"] else "失败"
        print(f"  {step['index']:>2}. [{step['kind']:<5}] {mark:<2} {step['name']}｜{step['detail']}")
    for note in result.notes:
        print(f"  说明：{note}")


def _refusal(machine, event, payload=None):
    before = machine.state
    try:
        machine.fire(event, payload)
    except (IllegalTransition, AmbiguousTransition, TerminalState) as exc:
        print(f"  拒绝 {type(exc).__name__}：{exc}")
        print(f"    状态 {before} → {machine.state}（不变）｜累计拒绝 {len(machine.refusals())} 次")
        return type(exc).__name__
    raise AssertionError(f"这一步本应被拒绝：{before} --{event}--> {machine.state}")


# --------------------------------------------------------------------------
# 五、十段演示
# --------------------------------------------------------------------------

def demo_1_pipeline():
    _show("① 路由 → 并行取证 → 手工传入通过事件，只写一次")
    print(f"任务（虚构）：{TASK_TEXT}")
    machine, table = make_machine("paper-001")
    ledger = StepLedger()

    classified = route({"paper_id": "paper-001"}, RuleClassifier(), make_handlers(),
                       ALLOWED_CATEGORIES, handler_kinds=HANDLER_KINDS, ledger=ledger)
    print(f"路由停止原因 = {classified.stop_reason}｜输出 = {_json(classified.output)}")
    data = classified.output["data"] if classified.stop_reason == "completed" else None
    category = data.get("category") if isinstance(data, dict) else None
    expected = STATUS_CATEGORY.get(RECORDS["paper-001"]["status"])
    machine.fire("classified", {"category": category if category == expected else None})
    if machine.finished:
        _machine_report(machine, table)
        return

    required = machine.context["required_evidence"]
    print(f"原始论文记录中的取证要求 = {required}")

    evidence = parallel_section(
        [{"id": paper_id} for paper_id in required],
        EvidenceFetcher(), merge_evidence, ledger=ledger)
    if evidence.stop_reason == "subtasks_invalid":
        print(f"取证停止原因 = {evidence.stop_reason}")
        machine.fire("evidence_invalid")
        _machine_report(machine, table)
        return
    print(f"取证停止原因 = {evidence.stop_reason}｜收齐 {len(evidence.output)} 份结果")
    machine.context["evidence"] = evidence.output
    machine.fire("evidence_collected")
    # 演示调用方扮演复核人，手工给出决定，应在收齐回执之后进行。
    machine.fire("accepted")
    _machine_report(machine, table)
    print("进入 reviewed 前后的动作顺序（退出 → 转移 action → 进入）：")
    print("  " + " → ".join(machine.context["hook_log"][-3:]))
    print("整条流水线的台账：")
    for step in ledger.as_list():
        mark = "ok" if step["ok"] else "失败"
        print(f"  {step['index']:>2}. [{step['kind']:<5}] {mark:<2} {step['name']}｜{step['detail']}")
    print(f"合计：模型步骤 {ledger.count(KIND_MODEL)} 次，代码步骤 {ledger.count(KIND_CODE)} 次")

    _refusal(machine, "accepted")
    print(f"  终态再发同一事件：写入次数仍是 {len(table.writes)}——终态没有出边，动作不会再跑一遍。")


def demo_2_refusals():
    _show("② 运行期拒绝：非法事件／守卫不成立／歧义／终态，状态一律不变")
    machine, table = make_machine()
    _refusal(machine, "ship_it")                       # 事件不在允许表
    _refusal(machine, "accepted")                      # 当前状态不接受该事件
    machine.fire("classified", {"category": "复核"})
    _refusal(machine, "evidence_collected")            # 守卫不成立：证据还没收齐
    print(f"  上下文里的证据 = {machine.context['evidence']}｜要求 = "
          f"{machine.context['required_evidence']}")
    before_ask = len(machine.trace())
    print(f"  can_fire('evidence_collected') = {machine.can_fire('evidence_collected')}"
          "（只问能不能，不改状态、不执行动作、不写记录）")
    print(f"  问之前记录 {before_ask} 条，问之后 {len(machine.trace())} 条，"
          f"状态仍是 {machine.state}")
    machine.fire("cancel")
    _refusal(machine, "classified", {"category": "复核"})   # 终态不接受任何事件
    _machine_report(machine, table)

    print("\n[两条守卫同时成立] 拒绝移动，而不是取第一条：")
    always = lambda context, payload: True
    ambiguous = StateMachine(
        ("s", "t", "u"), ("go",),
        [Transition("s", "go", "t", guard=always), Transition("s", "go", "u", guard=always)],
        initial="s", terminals=("t", "u"))
    _refusal(ambiguous, "go")
    print("  → 表能构造成功（守卫是否互斥要看运行时的上下文），但运行期一旦发现目标不唯一就停下。")


def demo_3_table_validation():
    _show("③ 构造期校验：表不合法就不许运行")
    always = lambda context, payload: True

    def attempt(label, states, events, rows, terminals, initial="s"):
        try:
            StateMachine(states, events, rows, initial=initial, terminals=terminals)
        except TableError as exc:
            print(f"  {label}：TableError｜{exc}")
            return
        raise AssertionError(f"这张坏表本应在构造期被拒绝：{label}")

    attempt("同一 (状态, 事件) 两条无条件行", ("s", "t", "u"), ("go",),
            [Transition("s", "go", "t"), Transition("s", "go", "u")], ("t", "u"))
    attempt("无条件行与守卫行混用", ("s", "t", "u"), ("go",),
            [Transition("s", "go", "t"), Transition("s", "go", "u", guard=always)], ("t", "u"))
    attempt("终态还有出边", ("s", "t"), ("go",),
            [Transition("s", "go", "t"), Transition("t", "go", "s")], ("t",))
    attempt("声明了到不了的状态", ("s", "t", "u"), ("go",),
            [Transition("s", "go", "t")], ("t", "u"))
    attempt("非终态没有任何出边", ("s", "t", "u"), ("go",),
            [Transition("s", "go", "t")], ("t",))
    attempt("一个终态都没声明", ("s", "t"), ("go",),
            [Transition("s", "go", "t")], ())
    attempt("引用未声明的事件", ("s", "t"), ("go",),
            [Transition("s", "ship", "t")], ("t",))
    attempt("守卫不是可调用对象", ("s", "t"), ("go",),
            [Transition("s", "go", "t", guard=True)], ("t",))
    print("  → 这些都在 fire() 之前被挡住：坏表不会先跑一半再暴露问题。")
    print("\n本章使用的转移表（构造期已通过校验）：")
    print(table_text())


def demo_4_routing():
    _show("④ 路由：模型只分类，走哪条路径由代码按允许表决定")
    for paper_id in ("paper-003", "paper-004", "paper-006", "paper-999"):
        classifier = RuleClassifier()
        result = route({"paper_id": paper_id}, classifier, make_handlers(),
                       ALLOWED_CATEGORIES, handler_kinds=HANDLER_KINDS)
        status = RECORDS.get(paper_id, {}).get("status", "记录不存在")
        print(f"\n[{paper_id}｜{status}] 停止原因 = {result.stop_reason}")
        print(f"  台账类别 = {result.ledger.names()}｜模型步骤 {result.model_calls} 次")
        if result.output is not None:
            print(f"  输出 = {_json(result.output)}")
        for note in result.notes:
            print(f"  说明：{note}")

    print("\n  → 这两条记录的引用清单本来就是空的，所以取证要求是空列表；"
          "空要求**不等于**证据齐全（演示⑥里守卫同样不成立）。")
    print("\n[分类结构不合格] 替身返回字符串而不是对象：")
    _ledger_report(route({"paper_id": "paper-001"}, RuleClassifier(mode="bad_structure"),
                         make_handlers(), ALLOWED_CATEGORIES, handler_kinds=HANDLER_KINDS))
    print("\n[分类步骤抛异常] 只记类型名，异常原文不进台账：")
    _ledger_report(route({"paper_id": "paper-001"}, RuleClassifier(mode="raise"),
                         make_handlers(), ALLOWED_CATEGORIES, handler_kinds=HANDLER_KINDS))

    print("\n[允许表与处理器对不上] 连分类都不发起：")
    classifier = RuleClassifier()
    broken = route({"paper_id": "paper-001"}, classifier, {"复核": make_handlers()["复核"]},
                   ALLOWED_CATEGORIES, handler_kinds=HANDLER_KINDS)
    _ledger_report(broken)
    print(f"  分类替身实际被调用次数 = {len(classifier.calls)}")


def demo_5_sectioning():
    _show("⑤ 分段并行：等齐全部结果（含失败结果）再由代码汇合")
    subtasks = [{"id": "paper-002"}, {"id": "paper-007"}]
    fetcher = EvidenceFetcher()
    result = parallel_section(subtasks, fetcher, merge_evidence)
    _ledger_report(result)
    print(f"  汇合结果 = {_json(result.output)}")
    print(f"  取证替身实际被调用 = {fetcher.calls}")
    print("  → paper-007 的 NOT_FOUND 是**有结果**：它照样占一个位置，"
          "汇合不会把它丢掉，也不会替它编一条记录。")

    print("\n[一个分支抛异常] 其余结果照样收齐：")
    fetcher = EvidenceFetcher(raise_on=("paper-002",))
    result = parallel_section(subtasks, fetcher, merge_evidence)
    _ledger_report(result)
    print(f"  汇合结果 = {_json(result.output)}")
    print(f"  模型步骤计数 = {result.model_calls}（一次执行只记一行，失败不重复计数）")

    print("\n[成功信封缺 data] 不合格回执不许当成成功往下传：")
    fetcher = EvidenceFetcher(bad_receipt_on=("paper-007",))
    result = parallel_section(subtasks, fetcher, merge_evidence)
    print(f"  停止原因 = {result.stop_reason}｜paper-007 的结果 = {_json(result.output['paper-007'])}")
    print(f"  台账里的失败步骤 = {result.ledger.failed()}")

    print("\n[子任务清单不合法] 整批校验，一个都不执行：")
    for label, bad in (("id 重复", [{"id": "paper-002"}, {"id": "paper-002"}]),
                       ("类别不合法", [{"id": "paper-002", "kind": "magic"}]),
                       ("清单为空", [])):
        fetcher = EvidenceFetcher()
        result = parallel_section(bad, fetcher, merge_evidence)
        print(f"  {label}：停止原因 = {result.stop_reason}｜替身实际被调用 {len(fetcher.calls)} 次")


def demo_6_merge_guard():
    _show("⑥ 少一份结果：守卫不成立就不进评估，超时是显式失败")
    machine, table = make_machine("paper-001")
    machine.fire("classified", {"category": "复核"})
    partial = parallel_section([{"id": "paper-002"}], EvidenceFetcher(), merge_evidence)
    machine.context["evidence"] = partial.output
    print(f"只收齐 {len(partial.output)} 份：{sorted(partial.output)}｜"
          f"要求 {machine.context['required_evidence']}")
    _refusal(machine, "evidence_collected")
    machine.fire("evidence_timeout")
    _machine_report(machine, table)
    print("  → 汇合规则由守卫兜底：少一份就不许进评估；等不到就走显式失败，"
          "而不是拿半批证据当齐全。")

    print("\n[要求清单为空] 同样不算齐（不允许“没有要求就通过”）：")
    empty_machine, _ = make_machine("paper-002", required=())
    empty_machine.fire("classified", {"category": "补证"})
    _refusal(empty_machine, "evidence_collected")

    print("\n[修正额度用尽] 环能不能停，取决于守卫里的计数：")
    machine, table = make_machine("paper-001", max_revisions=2)
    machine.fire("classified", {"category": "复核"})
    machine.context["evidence"] = merge_evidence(
        [{"id": i, "result": ok_result({"paper_id": i})} for i in ("paper-002", "paper-007")])
    machine.fire("evidence_collected")
    for round_index in range(1, 4):
        rows = machine.matching("needs_revision")
        target = rows[0].target if len(rows) == 1 else None
        print(f"  第 {round_index} 次 needs_revision：iterations = {machine.context['iterations']}"
              f" / 上限 {machine.context['max_revisions']}｜守卫选中的目标 = {target}")
        machine.fire("needs_revision")
        if machine.finished:
            break
        machine.fire("revised")
    _refusal(machine, "needs_revision")
    _machine_report(machine, table)
    print(f"  状态机本身不保证终止：revising → evaluating 是个环，"
          f"停下来靠的是守卫里的计数（第 06 章的预算思路）。")


def demo_7_voting():
    _show("⑦ 投票：严格多数才采纳，平票显式停止")
    task = {"question": "paper-002 现在能直接借阅吗？", "paper_id": "paper-002"}
    truth = borrowable_label("paper-002")
    print(f"虚构语料自带的事实 = {truth}（真实系统里这种对照往往拿不到）")

    for label, labels, times in (
            ("2:1 严格多数", ("不能借阅", "不能借阅", "能借阅"), 3),
            ("1:1 平票", ("不能借阅", "能借阅"), 2),
            ("全票一致但与事实相反", ("能借阅", "能借阅", "能借阅"), 3)):
        votes = ScriptedVotes(labels)
        result = parallel_vote(task, votes, times)
        print(f"\n[{label}] 停止原因 = {result.stop_reason}｜输出 = {_json(result.output)}")
        print(f"  替身实际被调用 {len(votes.calls)} 次｜模型步骤 {result.model_calls} 次"
              f"｜代码步骤 {result.code_steps} 次")
        for note in result.notes:
            print(f"  说明：{note}")
        if result.completed:
            print(f"  与事实对照 = {'一致' if result.output == truth else '不一致'}")
    print("\n  → 计票是代码步骤，采纳规则是代码定的；但投票**不保证正确**："
          "三次都错也会全票通过。")

    print("\n[次数配置不合法] 一次都不跑：")
    votes = ScriptedVotes(("能借阅",))
    result = parallel_vote(task, votes, 1)
    print(f"  停止原因 = {result.stop_reason}｜替身实际被调用 {len(votes.calls)} 次")


def demo_8_orchestrator():
    _show("⑧ 编排－执行：计划整批合格才派 worker，失败如实标注")
    goal = "汇总 paper-001 及其引用的复核证据"
    planner, worker, synthesizer = RulePlanner(), RuleWorker(), RuleSynthesizer()
    result = orchestrate(goal, planner, worker, synthesizer, max_workers=3)
    _ledger_report(result)
    print(f"  综合输出 = {_json(result.output)}")
    print(f"  worker 实际被调用 = {worker.calls}")

    print("\n[计划超出上限] 一个 worker 都不派：")
    planner = RulePlanner(ids=("paper-001", "paper-002", "paper-007", "paper-003"))
    worker = RuleWorker()
    result = orchestrate(goal, planner, worker, RuleSynthesizer(), max_workers=3)
    print(f"  停止原因 = {result.stop_reason}｜worker 实际被调用 {len(worker.calls)} 次")
    for note in result.notes:
        print(f"  说明：{note}")

    print("\n[计划字段不合法／计划为空] 同样整批不派：")
    for mode in ("bad_fields", "empty"):
        worker = RuleWorker()
        result = orchestrate(goal, RulePlanner(mode=mode), worker, RuleSynthesizer(), max_workers=3)
        print(f"  mode={mode}：停止原因 = {result.stop_reason}"
              f"｜worker 实际被调用 {len(worker.calls)} 次")

    print("\n[一个 worker 抛异常] 其余结果照样收齐并综合：")
    worker = RuleWorker(raise_on=("paper-002",))
    result = orchestrate(goal, RulePlanner(), worker, RuleSynthesizer(), max_workers=3)
    print(f"  停止原因 = {result.stop_reason}｜综合输出 = {_json(result.output)}")
    print(f"  台账里的失败步骤 = {result.ledger.failed()}")
    print(f"  模型步骤计数 = {result.model_calls}（plan 1 + worker 3 + synthesize 1）")

    print("\n[综合回执不合格] 走完了也不算成功输出：")
    result = orchestrate(goal, RulePlanner(), RuleWorker(), RuleSynthesizer(mode="bad_receipt"),
                         max_workers=3)
    print(f"  停止原因 = {result.stop_reason}｜输出 = {result.output}")
    for note in result.notes:
        print(f"  说明：{note}")


def demo_9_evaluator_optimizer():
    _show("⑨ 评估－优化：生成与评估分离，轮次有硬上限")
    task = "给 paper-001 写一份复核草稿"
    generator, evaluator = RuleGenerator(), RuleEvaluator()
    result = evaluate_optimize(task, generator, evaluator, max_rounds=3)
    _ledger_report(result)
    print(f"  最终草稿 = {_json(result.output['data'])}")
    print(f"  生成替身收到的反馈序列 = {generator.calls}")
    print(f"  独立代码检查 missing_fields = {missing_fields(result.output['data'])}")

    print("\n[评估一直要求修正] 轮次用尽就显式停止：")
    generator = RuleGenerator(ignore_feedback=True)
    result = evaluate_optimize(task, generator, RuleEvaluator(mode="always_revise"), max_rounds=2)
    print(f"  停止原因 = {result.stop_reason}｜模型步骤 {result.model_calls} 次"
          f"｜代码步骤 {result.code_steps} 次")
    for note in result.notes:
        print(f"  说明：{note}")
    print(f"  停止时草稿仍缺字段 = {missing_fields(result.output['data'])}"
          "（停下来不等于稿子合格）")

    print("\n[revise 却不给缺口] 下一轮只是重掷骰子，判为不可用：")
    result = evaluate_optimize(task, RuleGenerator(), RuleEvaluator(mode="empty_gaps"), max_rounds=3)
    print(f"  停止原因 = {result.stop_reason}｜模型步骤 {result.model_calls} 次")
    for note in result.notes:
        print(f"  说明：{note}")

    print("\n[评估结论不是可用结构／评估步骤抛异常]：")
    for mode in ("bad_verdict", "raise"):
        result = evaluate_optimize(task, RuleGenerator(), RuleEvaluator(mode=mode), max_rounds=3)
        print(f"  mode={mode}：停止原因 = {result.stop_reason}"
              f"｜台账里的失败步骤 = {result.ledger.failed()}")


def demo_10_self_evaluation():
    _show("⑩ 反模式：生成者兼任评估者，循环形状一样，保证却没了")
    task = "给 paper-001 写一份复核草稿"
    generator = RuleGenerator()
    result = evaluate_optimize(task, generator, self_approve, max_rounds=3)
    _ledger_report(result)
    draft = result.output["data"]
    print(f"  草稿 = {_json(draft)}")
    print(f"  独立代码检查 missing_fields = {missing_fields(draft)}")
    print(f"  生成替身被调用 {len(generator.calls)} 次，收到的反馈 = {generator.calls}")
    print("  → 台账上同样是 generate:1 ＋ evaluate:1，停止原因同样是 completed；"
          "差别不在循环形状，而在评估是否独立、判据是否可核对。")
    print("  → 代码能校验结构与轮次，**不能**证明两个模型调用真的互相独立；"
          "这一条要靠人把判据分开写，并留下可核对的检查。")

    print("\n[对照：同一份草稿交给独立评估替身]：")
    evaluator = RuleEvaluator()
    honest = evaluate_optimize(task, RuleGenerator(), evaluator, max_rounds=3)
    print(f"  停止原因 = {honest.stop_reason}｜第一轮草稿缺字段 = "
          f"{missing_fields(evaluator.calls[0]) if evaluator.calls else None}")
    print(f"  最终草稿缺字段 = {missing_fields(honest.output['data'])}")


DEMOSTS = (
    ("① 端到端流水线", demo_1_pipeline),
    ("② 运行期拒绝", demo_2_refusals),
    ("③ 构造期校验", demo_3_table_validation),
    ("④ 路由", demo_4_routing),
    ("⑤ 分段并行与汇合", demo_5_sectioning),
    ("⑥ 汇合守卫与修正额度", demo_6_merge_guard),
    ("⑦ 投票", demo_7_voting),
    ("⑧ 编排－执行", demo_8_orchestrator),
    ("⑨ 评估－优化", demo_9_evaluator_optimizer),
    ("⑩ 自我评估反模式", demo_10_self_evaluation),
)


if __name__ == "__main__":
    print("离线教学演示：模型入口是规则化替身，转移表校验、汇合、计票、预算与停止判断是真实代码")
    print(f"状态机：{len(STATES)} 个状态（终态 {len(TERMINALS)} 个）、{len(EVENTS)} 个事件、"
          f"修正上限 {MAX_REVISIONS} 轮")
    for _, demo in DEMOSTS:
        demo()
    print("\n全部演示结束：没有发送任何网络请求，没有调用任何模型。")
