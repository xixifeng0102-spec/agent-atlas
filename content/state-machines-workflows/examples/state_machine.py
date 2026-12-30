"""第 07 章机制层之一：显式状态机（状态、事件、转移、守卫、动作、记录）。

设计取向与第 06 章一致：**能由代码判定的事不交给模型**。这里没有任何模型调用，
也没有网络代码；状态机只认转移表，表在构造期就要合法，运行期每一次拒绝都留痕。

三个运行期拒绝互不相同，正文按这个区分讲：
* ``IllegalTransition``：当前状态不接受这个事件，或守卫全不成立——状态不变。
* ``AmbiguousTransition``：同一 (状态, 事件) 有多条守卫同时成立——**拒绝移动**，
  而不是"取第一条"。取第一条会把表的不确定性藏起来。
* ``TerminalState``：终态不接受任何事件。

状态机本身**不保证终止**：``revising → evaluating`` 这种环能不能停下来，
取决于守卫里的计数与上限（第 06 章的预算思路），引擎只负责如实执行表。
"""

import json


class StateMachineError(Exception):
    """状态机相关错误的基类。"""


class TableError(StateMachineError):
    """转移表本身不合法：构造期就拒绝，不进入运行。"""


class IllegalTransition(StateMachineError):
    """当前状态不接受该事件（无对应行，或守卫全不成立）。"""


class AmbiguousTransition(StateMachineError):
    """同一 (状态, 事件) 有多条守卫同时成立，无法确定唯一目标。"""


class TerminalState(StateMachineError):
    """终态不接受任何事件。"""


class Transition:
    """一行转移：``state --event[guard]--> target``，可带一个动作。

    ``guard(context, payload) -> bool``：只读守卫，决定这一行此刻是否适用。
    ``action(context, payload)``：转移时执行的动作（写操作只允许写隔离内存表）。
    ``note``：给人看的说明，会原样进运行记录。
    """

    def __init__(self, state, event, target, guard=None, action=None, note=""):
        self.state = state
        self.event = event
        self.target = target
        self.guard = guard
        self.action = action
        self.note = note

    def label(self):
        guard = "［有守卫］" if self.guard is not None else ""
        return f"{self.state} --{event_label(self.event)}{guard}--> {self.target}"


def event_label(event):
    return event if isinstance(event, str) else str(event)


class StateMachine:
    """一台确定状态机：同一 (状态, 事件, 上下文) 只能有一个目标状态。

    守卫只读 ``context`` 和事件数据，状态变更交给动作；调用方须保证守卫无副作用。
    引擎自己只维护 ``state`` 与 ``log``，不把状态藏进上下文中。
    """

    def __init__(self, states, events, transitions, initial, terminals,
                 context=None, on_enter=None, on_exit=None):
        self.states = frozenset(states)
        self.events = frozenset(events)
        self.initial = initial
        self.terminals = frozenset(terminals)
        self.transitions = tuple(transitions)
        self.context = dict(context or {})
        self.on_enter = dict(on_enter or {})
        self.on_exit = dict(on_exit or {})
        self.log = []
        self._groups = {}
        self._validate()
        self.state = initial
        self._record_enter(initial, "初始状态")

    # ---------- 构造期校验：表不合法就不许运行 ----------

    def _validate(self):
        if self.initial not in self.states:
            raise TableError(f"初始状态不在状态集合里：{self.initial}")
        if not self.terminals <= self.states:
            raise TableError("终态必须是状态集合的子集")
        if not self.terminals:
            raise TableError("至少要声明一个终态，否则无法判断流程是否结束")
        for name, hook in list(self.on_enter.items()) + list(self.on_exit.items()):
            if name not in self.states:
                raise TableError(f"动作挂在未声明的状态上：{name}")
            if not callable(hook):
                raise TableError(f"状态动作必须可调用：{name}")

        for row in self.transitions:
            if row.state not in self.states or row.target not in self.states:
                raise TableError(f"转移引用了未声明的状态：{row.label()}")
            if row.event not in self.events:
                raise TableError(f"转移引用了未声明的事件：{row.label()}")
            if row.state in self.terminals:
                raise TableError(f"终态不许有出边：{row.label()}")
            for hook in (row.guard, row.action):
                if hook is not None and not callable(hook):
                    raise TableError(f"守卫与动作必须可调用：{row.label()}")
            self._groups.setdefault((row.state, row.event), []).append(row)

        for (state, event), rows in self._groups.items():
            unconditional = [r for r in rows if r.guard is None]
            if len(unconditional) > 1:
                raise TableError(f"同一 (状态, 事件) 有多条无条件转移：{state}/{event}")
            if unconditional and len(rows) > 1:
                raise TableError(
                    f"无条件转移与带守卫转移混在同一 (状态, 事件)：{state}/{event}"
                    "——无条件行永远成立，守卫行就成了死代码或歧义源"
                )

        for state in self.states - self.terminals:
            if not any(row.state == state for row in self.transitions):
                raise TableError(f"非终态没有任何出边，运行会卡死：{state}")

        reachable = {self.initial}
        frontier = [self.initial]
        while frontier:
            current = frontier.pop()
            for row in self.transitions:
                if row.state == current and row.target not in reachable:
                    reachable.add(row.target)
                    frontier.append(row.target)
        unreachable = self.states - reachable
        if unreachable:
            raise TableError(f"表里声明了从初始状态到不了的状态：{sorted(unreachable)}")

    # ---------- 运行期 ----------

    def _record_enter(self, state, note):
        hook = self.on_enter.get(state)
        if hook is not None:
            hook(self.context)
        self.log.append({
            "step": len(self.log) + 1, "kind": "enter", "state": state, "note": note,
        })

    def _refuse(self, event, reason, error):
        self.log.append({
            "step": len(self.log) + 1, "kind": "refused", "state": self.state,
            "event": event, "reason": reason,
        })
        raise error

    def matching(self, event, payload=None):
        """返回此刻守卫成立的转移行（不移动状态），供"先检查再执行"使用。"""
        rows = self._groups.get((self.state, event), ())
        return [r for r in rows if r.guard is None or r.guard(self.context, payload)]

    def can_fire(self, event, payload=None):
        """只问"能不能"，不改状态、不执行动作、不写记录。"""
        if self.state in self.terminals:
            return False
        return len(self.matching(event, payload)) == 1

    def fire(self, event, payload=None):
        """执行一次转移。拒绝时状态不变，但记录里一定留下一行 refused。"""
        if event not in self.events:
            self._refuse(event, f"事件不在允许表里：{event}",
                         IllegalTransition(f"事件不在允许表里：{event}"))
        if self.state in self.terminals:
            self._refuse(event, f"终态 {self.state} 不接受任何事件",
                         TerminalState(f"终态 {self.state} 不接受任何事件"))
        rows = self._groups.get((self.state, event), ())
        if not rows:
            self._refuse(event, f"状态 {self.state} 不接受事件 {event}",
                         IllegalTransition(f"状态 {self.state} 不接受事件 {event}"))
        matches = self.matching(event, payload)
        if not matches:
            self._refuse(event, f"事件 {event} 的守卫全不成立",
                         IllegalTransition(f"事件 {event} 的守卫全不成立"))
        if len(matches) > 1:
            targets = sorted({r.target for r in matches})
            self._refuse(event, f"多条守卫同时成立，目标不唯一：{targets}",
                         AmbiguousTransition(f"多条守卫同时成立，目标不唯一：{targets}"))

        row = matches[0]
        before = self.state
        exit_hook = self.on_exit.get(before)
        if exit_hook is not None:
            exit_hook(self.context)
        if row.action is not None:
            row.action(self.context, payload)
        self.state = row.target
        self.log.append({
            "step": len(self.log) + 1, "kind": "transition", "before": before,
            "event": event, "after": row.target, "note": row.note,
        })
        self._record_enter(row.target, row.note or "转移进入")
        return row.target

    @property
    def finished(self):
        return self.state in self.terminals

    def trace(self):
        """运行记录：进入、转移、拒绝都在里面，拒绝不改状态这一事实可核对。"""
        return tuple(self.log)

    def state_path(self):
        return tuple(e["after"] for e in self.log if e["kind"] == "transition")

    def refusals(self):
        return tuple(e for e in self.log if e["kind"] == "refused")

    def summary(self):
        return {
            "state": self.state,
            "finished": self.finished,
            "transitions": len(self.state_path()),
            "refusals": len(self.refusals()),
            "path": list(self.state_path()),
        }


def canonical_payload(payload):
    """与第 06 章同一套规范化写法：键排序后再比，避免同一事件的不同写法被当成两件事。"""
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False)
