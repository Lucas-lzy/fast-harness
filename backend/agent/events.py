"""时间线事件：主 loop 与 sub agent 共用的事件汇聚点。

统一事件协议（后端 -> 前端，WS JSON）：
    round_start   {index}                        新一轮开始
    token         {content}                      文本流（属于当前轮的 Thought）
    action        {round, id, name, args}        工具调用
    observation   {round, action_id, name, summary, raw, is_error, duration_ms}
    repeat_detected {round, action_id, previous_round}  重复调用检测
    artifact      {path, name, kind}             产物
    final_answer  {content}                      收敛
    done          {status}                       结束
    error         {message}                      异常

sub agent 的事件会由 EventSink 自动打上 parent（当前 tool_call id），
前端据此把 sub agent 的轮次嵌套到 delegate 动作之下。
"""

from __future__ import annotations

import contextvars
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

# 事件回调：接收一个事件 dict（含 "type"），异步发送
EventCallback = Callable[[dict], Awaitable[None]]

# 当前正在执行的 tool_call id（用于给 sub agent 事件打 parent 标签）
_current_action_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_action_id", default=None
)


@asynccontextmanager
async def action_scope(action_id: str) -> AsyncIterator[None]:
    """设置当前 tool_call 作用域，供 sub agent 事件自动打 parent 标签。

    参数:
        action_id: 当前执行的 tool_call id。
    """
    token = _current_action_id.set(action_id)
    try:
        yield
    finally:
        _current_action_id.reset(token)


class EventSink:
    """时间线事件汇聚点：主 loop 与 sub agent 共用，向前端广播事件。

    属性:
        _emit: 底层发送回调（通常是 websocket.send_json）。
    """

    def __init__(self, emit: EventCallback) -> None:
        """初始化汇聚点。

        参数:
            emit: 底层发送回调。
        """
        self._emit = emit

    async def send(self, event: dict) -> None:
        """发送一个事件；若当前处于某 tool_call 作用域内且事件未标 parent，则自动打上。"""
        parent = _current_action_id.get()
        if parent is not None and "parent" not in event:
            event["parent"] = parent
        await self._emit(event)
