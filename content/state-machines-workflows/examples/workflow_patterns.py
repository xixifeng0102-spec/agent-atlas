"""第 07 章机制层之二：四种经典工作流模式 ＋ 步骤台账。

模式分类取自 Anthropic《Building effective agents》（2024-12-19 发布，2026-11-18 核验）：
routing、parallelization（sectioning / voting）、orchestrator-workers、evaluator-optimizer。
原文说这些构件"不是规定式的"（"These building blocks aren't prescriptive."），
本章把它们当**常用设计分类**实现，不当强制规范；页面另有 prompt chaining，见 07.3。

每个模式都遵守同一条分工：**模型负责生成或判断，代码负责校验、汇合、计数与停止**。
台账（``StepLedger``）把每一步标成 ``code`` 或 ``model``，这样"哪些保证来自代码"
是可以指着记录回答的，而不是靠形容词。一次执行只记一行，失败也不重复计数。

本文件不含网络代码，也不调用任何模型；模型入口都是传进来的可调用对象，
离线演示传入的是明确标注的规则化替身（见 workflow_samples.py）。
"""

import json

KIND_CODE = "code"
KIND_MODEL = "model"
STEP_KINDS = (KIND_CODE, KIND_MODEL)

STOP_REASONS = (
    "completed",                    # 正常走完
    "completed_with_failures",      # 走完了，但有分支/worker 失败，已显式标注
    "unknown_category",             # 路由：分类不在允许表，走显式 fallback
    "classifier_invalid",           # 路由：分类步骤没给出可用结构
    "routing_table_invalid",        # 路由：允许表与处理器对不上，分类都不发起
    "subtasks_invalid",             # 并行：子任务清单不合法，一个都不执行
    "vote_config_invalid",          # 投票：次数配置不合法
    "no_majority",                  # 投票：没有严格多数，不随便挑一个
    "plan_invalid",                 # 编排：计划未通过校验，一个 worker 都不派
    "worker_budget",                # 编排：计划超出 worker 上限
    "evaluator_invalid",            # 评估-优化：生成或评估结论不是可用结构
    "revision_budget",              # 评估-优化：修正轮次用尽仍未通过
    "config_invalid",               # 通用：模式参数不合法
)

RESULT_ERROR_CODES = (
    "NOT_FOUND",                    # 业务结果：查的东西不存在（第 05.4 节的区分）
    "WORKER_FAILED",                # 执行结果：该分支没取得有效回执
)


class WorkflowError(Exception):
    """工作流配置或契约错误。"""


def ok_result(data):
    return {"ok": True, "data": data}


def error_result(code, message):
    if code not in RESULT_ERROR_CODES:
        raise WorkflowError(f"未登记的错误码：{code}")
    return {"ok": False, "error": {"code": code, "message": message}}


def json_safe(value):
    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        return False
    return True


def check_receipt(result):
    """worker／分支回执的信封契约，与第 06 章同一套判据。

    成功必须有 ``data`` **键**（值可以是 null／空串／空列表／空对象），
    失败必须有登记过的错误码与非空消息，两者都要能安全编码成 JSON。
    不合格的回执不许当成成功往下传。
    """
    if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
        raise WorkflowError("回执必须是带布尔 ok 的对象")
    if result["ok"]:
        if "data" not in result:
            raise WorkflowError("成功回执必须带 data 字段")
        if not json_safe(result):
            raise WorkflowError("成功回执里有无法安全序列化的内容")
        return result
    error = result.get("error")
    if not isinstance(error, dict):
        raise WorkflowError("失败回执必须带 error 对象")
    if error.get("code") not in RESULT_ERROR_CODES:
        raise WorkflowError(f"错误码不在登记表里：{error.get('code')}")
    if not isinstance(error.get("message"), str) or not error["message"].strip():
        raise WorkflowError("失败回执必须带非空消息")
    if not json_safe(result):
        raise WorkflowError("失败回执里有无法安全序列化的内容")
    return result


class StepLedger:
    """步骤台账：每一步是代码还是模型、成功还是失败，都记下来。"""

    def __init__(self):
        self.steps = []

    def record(self, kind, name, ok=True, detail=""):
        if kind not in STEP_KINDS:
            raise WorkflowError(f"步骤类别必须是 {STEP_KINDS}，收到 {kind}")
        self.steps.append({
            "index": len(self.steps) + 1, "kind": kind, "name": name,
            "ok": bool(ok), "detail": detail,
        })
        return self.steps[-1]

    def count(self, kind=None):
        return len([s for s in self.steps if kind is None or s["kind"] == kind])

    def names(self, kind=None):
        return tuple(s["name"] for s in self.steps
                     if kind is None or s["kind"] == kind)

    def failed(self):
        return tuple(s["name"] for s in self.steps if not s["ok"])

    def as_list(self):
        return tuple(self.steps)


class PatternResult:
    """一个模式跑完的结果：输出、停止原因、台账、模型调用次数。"""

    def __init__(self, pattern, output, stop_reason, ledger, notes=()):
        if stop_reason not in STOP_REASONS:
            raise WorkflowError(f"未登记的停止原因：{stop_reason}")
        self.pattern = pattern
        self.output = output
        self.stop_reason = stop_reason
        self.ledger = ledger
        self.notes = tuple(notes)

    @property
    def model_calls(self):
        return self.ledger.count(KIND_MODEL)

    @property
    def code_steps(self):
        return self.ledger.count(KIND_CODE)

    @property
    def completed(self):
        return self.stop_reason in ("completed", "completed_with_failures")

    def summary(self):
        return {
            "pattern": self.pattern,
            "stop_reason": self.stop_reason,
            "completed": self.completed,
            "model_calls": self.model_calls,
            "code_steps": self.code_steps,
            "notes": list(self.notes),
        }


def _run_guarded(fn, payload, ledger, kind, name):
    """执行一个分支/worker：一次执行记一行，异常与坏回执都转成受控的失败结果。

    这样整批不会因为一个分支抛异常而失去其余结果；台账里的失败行数与
    ``PatternResult.notes`` 里点名的失败分支对得上，不会把一次调用记成两次。
    记录里只留异常**类型名**，异常原文不进台账（与第 06 章同一条脱敏边界）。
    """
    step = ledger.record(kind, name)
    try:
        result = check_receipt(fn(payload))
    except Exception as exc:
        step["ok"] = False
        step["detail"] = f"未取得有效结果（{type(exc).__name__}）"
        return error_result("WORKER_FAILED", "该分支未取得有效结果。")
    step["ok"] = bool(result["ok"])
    step["detail"] = "成功回执" if result["ok"] else f"业务失败：{result['error']['code']}"
    return result


# ---------- 1. routing：先分类，再走预定义路径 ----------

def route(payload, classify, handlers, allowed, handler_kinds=None, ledger=None):
    """模型只做分类；**走哪条路径由代码按允许表决定**。

    分类不在允许表时走显式 ``unknown_category``，不静默落到"默认路径"——
    静默默认会把"模型没看懂"伪装成"已经处理了"。
    允许表与处理器对不上时，连分类都不发起。
    """
    ledger = ledger or StepLedger()
    kinds = handler_kinds or {}
    for category in allowed:
        if not callable(handlers.get(category)) or kinds.get(category, KIND_CODE) not in STEP_KINDS:
            ledger.record(KIND_CODE, "validate_routing_table", ok=False,
                          detail=f"类别 {category} 没有合格处理器")
            return PatternResult("routing", None, "routing_table_invalid", ledger,
                                 (f"允许表里的类别 {category} 没有合格处理器",))
    ledger.record(KIND_CODE, "validate_routing_table", detail=f"允许表 {tuple(allowed)}")

    step = ledger.record(KIND_MODEL, "classify")
    try:
        verdict = classify(payload)
    except Exception as exc:
        step["ok"] = False
        step["detail"] = f"分类步骤异常（{type(exc).__name__}）"
        return PatternResult("routing", None, "classifier_invalid", ledger,
                             ("分类步骤没有给出可用结果",))
    if not isinstance(verdict, dict) or not isinstance(verdict.get("category"), str):
        step["ok"] = False
        step["detail"] = "分类结构不合格"
        return PatternResult("routing", None, "classifier_invalid", ledger,
                             ("分类结果必须是带 category 字符串的对象",))
    category = verdict["category"]
    ledger.record(KIND_CODE, "validate_category", ok=category in allowed,
                  detail=f"category={category}")
    if category not in allowed:
        return PatternResult("routing", None, "unknown_category", ledger,
                             (f"分类 {category} 不在允许表 {tuple(allowed)}",))

    kind = kinds.get(category, KIND_CODE)
    result = _run_guarded(handlers[category], payload, ledger, kind, f"handler:{category}")
    stop = "completed" if result.get("ok") else "completed_with_failures"
    return PatternResult("routing", result, stop, ledger,
                         () if result.get("ok") else (f"路径 {category} 执行失败",))


# ---------- 2a. parallelization / sectioning：拆成独立子任务，程序汇合 ----------

def parallel_section(subtasks, run, aggregate, ledger=None):
    """独立子任务各自执行，**等齐全部结果（含失败结果）再由代码汇合**。

    子任务清单先整批校验（含每一步的类别），不合格就一个都不执行——
    与第 06.3 节"先检查整批再执行"同一条原则。
    本示例在单进程里按顺序执行这些子任务：它实现的是"可并行"的**逻辑结构**
    与汇合规则，不是真正的并发调度（那归第 27 章）。
    """
    ledger = ledger or StepLedger()
    if not isinstance(subtasks, (list, tuple)) or not subtasks:
        ledger.record(KIND_CODE, "validate_subtasks", ok=False, detail="子任务清单为空")
        return PatternResult("parallelization-sectioning", None, "subtasks_invalid",
                             ledger, ("子任务清单必须非空",))
    ids = [s.get("id") for s in subtasks if isinstance(s, dict)]
    kinds = [s.get("kind", KIND_MODEL) for s in subtasks if isinstance(s, dict)]
    if (len(ids) != len(subtasks)
            or any(not isinstance(i, str) or not i for i in ids)
            or len(set(ids)) != len(ids)
            or any(k not in STEP_KINDS for k in kinds)):
        ledger.record(KIND_CODE, "validate_subtasks", ok=False, detail="子任务字段不合法")
        return PatternResult("parallelization-sectioning", None, "subtasks_invalid",
                             ledger, ("每个子任务要有唯一非空 id 与合法类别",))
    ledger.record(KIND_CODE, "validate_subtasks", detail=f"{len(subtasks)} 个子任务")

    results = []
    for subtask in subtasks:
        kind = subtask.get("kind", KIND_MODEL)
        results.append({
            "id": subtask["id"],
            "result": _run_guarded(run, subtask, ledger, kind, f"section:{subtask['id']}"),
        })

    ledger.record(KIND_CODE, "aggregate", detail=f"汇合 {len(results)} 份结果")
    merged = aggregate(results)
    failed = [r["id"] for r in results if not r["result"].get("ok")]
    notes = tuple(f"分支 {i} 失败" for i in failed)
    stop = "completed_with_failures" if failed else "completed"
    return PatternResult("parallelization-sectioning", merged, stop, ledger, notes)


# ---------- 2b. parallelization / voting：同一任务多次运行，程序计票 ----------

def parallel_vote(task, run, times, ledger=None):
    """同一任务跑 ``times`` 次，**严格多数**才采纳；平票显式停止，不随便挑一个。

    计票是代码步骤。投票提高的是"多次采样里挑一个更常见的答案"的机会，
    它**不保证正确**：三次都错也会全票通过（正文 07.3 有这条边界）。
    """
    ledger = ledger or StepLedger()
    if not isinstance(times, int) or isinstance(times, bool) or times < 2:
        ledger.record(KIND_CODE, "validate_vote_config", ok=False, detail=f"times={times}")
        return PatternResult("parallelization-voting", None, "vote_config_invalid",
                             ledger, ("投票次数必须是 ≥2 的整数",))
    ledger.record(KIND_CODE, "validate_vote_config", detail=f"times={times}")

    labels = []
    for i in range(times):
        result = _run_guarded(run, task, ledger, KIND_MODEL, f"vote:{i + 1}")
        if result.get("ok"):
            labels.append(result["data"])
    tally = {}
    for label in labels:
        key = json.dumps(label, sort_keys=True, ensure_ascii=False)
        tally[key] = tally.get(key, 0) + 1
    ledger.record(KIND_CODE, "count_votes", detail=f"有效票 {len(labels)}/{times}")
    if not tally:
        return PatternResult("parallelization-voting", None, "no_majority", ledger,
                             ("没有有效票",))
    best = max(tally.values())
    winners = [k for k, v in tally.items() if v == best]
    if len(winners) != 1 or best * 2 <= times:
        return PatternResult("parallelization-voting", None, "no_majority", ledger,
                             (f"没有严格多数：{tally}",))
    return PatternResult("parallelization-voting", json.loads(winners[0]),
                         "completed", ledger, (f"票数 {best}/{times}",))


# ---------- 3. orchestrator-workers：中心拆解，worker 执行，中心综合 ----------

def orchestrate(goal, plan, work, synthesize, max_workers, ledger=None):
    """计划先过代码校验，**整批合格才派 worker**；综合只拿到收集回来的结果。

    与第 06.3 节"先检查整批再执行"同一条原则：计划不合法时一个 worker 都不派，
    避免"派了一半才发现计划有问题"留下撤不掉的既成事实。
    """
    ledger = ledger or StepLedger()
    if not isinstance(max_workers, int) or isinstance(max_workers, bool) or max_workers < 1:
        ledger.record(KIND_CODE, "validate_config", ok=False, detail=f"max_workers={max_workers}")
        return PatternResult("orchestrator-workers", None, "config_invalid", ledger,
                             ("max_workers 必须是 ≥1 的整数",))

    step = ledger.record(KIND_MODEL, "plan")
    try:
        proposed = plan(goal)
    except Exception as exc:
        step["ok"] = False
        step["detail"] = f"计划步骤异常（{type(exc).__name__}）"
        return PatternResult("orchestrator-workers", None, "plan_invalid", ledger,
                             ("计划步骤没有给出可用结果",))
    subtasks = proposed.get("subtasks") if isinstance(proposed, dict) else None
    if not isinstance(subtasks, list) or not subtasks:
        step["ok"] = False
        step["detail"] = "计划缺少子任务"
        return PatternResult("orchestrator-workers", None, "plan_invalid", ledger,
                             ("计划必须是带非空 subtasks 列表的对象",))
    if len(subtasks) > max_workers:
        ledger.record(KIND_CODE, "validate_plan", ok=False,
                      detail=f"{len(subtasks)} > 上限 {max_workers}")
        return PatternResult("orchestrator-workers", None, "worker_budget", ledger,
                             (f"计划超出 worker 上限 {max_workers}，整批不派",))
    ids = [s.get("id") for s in subtasks if isinstance(s, dict)]
    instructions = [s.get("instruction") for s in subtasks if isinstance(s, dict)]
    valid = (len(ids) == len(subtasks)
             and all(isinstance(i, str) and i for i in ids)
             and len(set(ids)) == len(ids)
             and all(isinstance(t, str) and t.strip() for t in instructions))
    if not valid:
        ledger.record(KIND_CODE, "validate_plan", ok=False, detail="子任务字段不合法")
        return PatternResult("orchestrator-workers", None, "plan_invalid", ledger,
                             ("每个子任务要有唯一非空 id 与非空 instruction",))
    ledger.record(KIND_CODE, "validate_plan", detail=f"{len(subtasks)} 个子任务合格")

    results = []
    for subtask in subtasks:
        results.append({
            "id": subtask["id"],
            "result": _run_guarded(work, subtask, ledger, KIND_MODEL, f"worker:{subtask['id']}"),
        })

    failed = [r["id"] for r in results if not r["result"].get("ok")]
    notes = tuple(f"worker {i} 失败" for i in failed)
    step = ledger.record(KIND_MODEL, "synthesize")
    try:
        final = check_receipt(synthesize(results))
    except Exception as exc:
        step["ok"] = False
        step["detail"] = f"综合结果不合格（{type(exc).__name__}）"
        return PatternResult("orchestrator-workers", None, "completed_with_failures",
                             ledger, notes + ("综合步骤没有给出合格回执",))
    ledger.record(KIND_CODE, "validate_synthesis")
    if not final["ok"]:
        step["ok"] = False
        step["detail"] = f"业务失败：{final['error']['code']}"
        return PatternResult("orchestrator-workers", None, "completed_with_failures",
                             ledger, notes + ("综合步骤返回失败回执",))
    stop = "completed_with_failures" if failed else "completed"
    return PatternResult("orchestrator-workers", final, stop, ledger, notes)


# ---------- 4. evaluator-optimizer：生成与评估分离，轮次有上限 ----------

def evaluate_optimize(task, generate, evaluate, max_rounds, ledger=None):
    """一个调用生成、另一个调用评估，**代码判结构与轮次**，循环有硬上限。

    评估结论必须是 ``{"verdict": "accept"|"revise", "gaps": [...]}``；
    ``revise`` 必须带非空缺口，否则下一轮只是重掷骰子（无效自我循环）。
    代码能校验结构与轮次，**不能**证明两个模型调用真的互相独立——
    把生成者当评估者会发生什么，见演示⑩。
    """
    ledger = ledger or StepLedger()
    if not isinstance(max_rounds, int) or isinstance(max_rounds, bool) or max_rounds < 1:
        ledger.record(KIND_CODE, "validate_config", ok=False, detail=f"max_rounds={max_rounds}")
        return PatternResult("evaluator-optimizer", None, "config_invalid", ledger,
                             ("max_rounds 必须是 ≥1 的整数",))
    ledger.record(KIND_CODE, "validate_rounds", detail=f"上限 {max_rounds} 轮")

    feedback = ()
    draft = None
    for round_index in range(1, max_rounds + 1):
        step = ledger.record(KIND_MODEL, f"generate:{round_index}")
        try:
            draft = check_receipt(generate(task, feedback))
        except Exception as exc:
            step["ok"] = False
            step["detail"] = f"生成回执不合格（{type(exc).__name__}）"
            return PatternResult("evaluator-optimizer", None, "evaluator_invalid",
                                 ledger, (f"第 {round_index} 轮生成没有合格回执",))
        if not draft["ok"]:
            step["ok"] = False
            step["detail"] = f"业务失败：{draft['error']['code']}"
            return PatternResult("evaluator-optimizer", None, "evaluator_invalid",
                                 ledger, (f"第 {round_index} 轮生成返回失败回执",))
        step = ledger.record(KIND_MODEL, f"evaluate:{round_index}")
        try:
            verdict = evaluate(task, draft["data"])
        except Exception as exc:
            step["ok"] = False
            step["detail"] = f"评估步骤异常（{type(exc).__name__}）"
            return PatternResult("evaluator-optimizer", None, "evaluator_invalid",
                                 ledger, (f"第 {round_index} 轮评估没有给出结果",))
        ok_structure = (isinstance(verdict, dict)
                        and verdict.get("verdict") in ("accept", "revise")
                        and isinstance(verdict.get("gaps"), list))
        if ok_structure:
            gaps = verdict["gaps"]
            ok_structure = all(isinstance(g, str) and g.strip() for g in gaps)
            if verdict["verdict"] == "revise" and not gaps:
                ok_structure = False
        ledger.record(KIND_CODE, f"validate_verdict:{round_index}", ok=ok_structure,
                      detail=f"verdict={verdict.get('verdict') if isinstance(verdict, dict) else '?'}")
        if not ok_structure:
            step["ok"] = False
            return PatternResult("evaluator-optimizer", draft, "evaluator_invalid",
                                 ledger, (f"第 {round_index} 轮评估结论不可用",))
        if verdict["verdict"] == "accept":
            return PatternResult("evaluator-optimizer", draft, "completed", ledger,
                                 (f"第 {round_index} 轮通过评估",))
        feedback = tuple(verdict["gaps"])

    return PatternResult("evaluator-optimizer", draft, "revision_budget", ledger,
                         (f"{max_rounds} 轮修正用尽仍未通过评估",))
