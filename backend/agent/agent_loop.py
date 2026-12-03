"""Agent 执行循环（ReAct：LLM 调用 → 工具调用 → 观察 → 循环）。

lead agent 与 sub agent 共用本循环；delegate 工具调用会并行执行。
循环每迭代一轮即一次 ReAct 轮次，向前端发 round_start / action / observation 事件。
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable

from backend.agent.events import action_scope
from backend.agent.llm import LLMClient
from backend.agent.model_router import ModelRouter
from backend.agent.tool_executor import ToolExecutor

# token 回调
TokenCallback = Callable[[str], Awaitable[None]]
# 时间线事件回调（接收含 "type" 的事件 dict）
EventCallback = Callable[[dict], Awaitable[None]]

# observation 摘要长度（前端 [▸ 原始] 展开全文）
_SUMMARY_LEN = 500
# observation raw 上限，避免超大 WS 帧
_RAW_LEN = 10000
# 单次 run 的最大 ReAct 轮次（防 LLM 死循环无限烧 token）
_MAX_ROUNDS = 50
# 工具结果注入 LLM 上下文前的截断长度（避免上下文爆掉）
_TOOL_RESULT_LEN = 12000


class AgentLoop:
    """通用执行循环：循环调用 LLM，处理工具调用，流式输出最终结果。

    属性:
        _model_router: 模型路由。
        _executor: 工具执行器。
        _tier: 模型档位（pro / fast / vlm）。
    """

    def __init__(self, model_router: ModelRouter, executor: ToolExecutor, tier: str = "pro", max_rounds: int = _MAX_ROUNDS) -> None:
        """初始化循环。

        参数:
            model_router: 模型路由。
            executor: 工具执行器。
            tier: 模型档位。
            max_rounds: 单次 run 的最大 ReAct 轮次（防死循环）。
        """
        self._model_router = model_router
        self._executor = executor
        self._tier = tier
        self._max_rounds = max_rounds

    async def run(
        self,
        system_prompt: str,
        conversation: list[dict],
        on_token: TokenCallback,
        on_event: EventCallback | None = None,
    ) -> None:
        """执行一轮对话（ReAct 循环）。

        参数:
            system_prompt: 系统提示词。
            conversation: 完整对话（不含 system），会被就地追加工具调用与结果。
            on_token: 文本增量回调（流式推送 Thought）。
            on_event: 时间线事件回调（round_start/action/observation/repeat_detected）。
        """
        base_url, api_key, model = self._model_router.resolve(self._tier)
        llm = LLMClient(base_url, api_key)
        tools = self._executor.tool_formats()

        round_index = 0
        # (name, args_json) -> 首次出现的轮次，用于重复调用检测
        seen_calls: dict[tuple[str, str], int] = {}

        while round_index < self._max_rounds:
            round_index += 1
            if on_event:
                await on_event({"type": "round_start", "index": round_index})

            messages = [{"role": "system", "content": system_prompt}, *conversation]
            resp = await llm.chat(model, messages, tools=tools, on_token=on_token)
            if not resp["tool_calls"]:
                return  # 纯文本答复，已流式输出（收敛）

            conversation.append({
                "role": "assistant",
                "content": resp["content"] or None,
                "tool_calls": resp["tool_calls"],
            })
            await self._execute_tool_calls(resp["tool_calls"], conversation, round_index, seen_calls, on_event)

        # 超出最大轮次：中止并把原因回传给用户（作为最终答复）
        if on_token:
            await on_token(f"\n\n（已达到最大执行轮次 {self._max_rounds}，任务已中止）")

    async def _execute_tool_calls(
        self,
        tool_calls: list[dict],
        conversation: list[dict],
        round_index: int,
        seen_calls: dict[tuple[str, str], int],
        on_event: EventCallback | None,
    ) -> None:
        """执行一批工具调用：delegate 并行、其余顺序；结果按原顺序追加到 conversation。"""
        delegate_indices = [i for i, tc in enumerate(tool_calls) if tc["function"]["name"] == "delegate"]
        results: dict[int, str] = {}

        async def run_one(tc: dict) -> str:
            name = tc["function"]["name"]
            args = self._parse_args(tc)
            action_id = tc.get("id", "")
            if on_event:
                await on_event({"type": "action", "round": round_index, "id": action_id, "name": name, "args": args})

            # 重复调用检测：与更早轮次相同调用
            sig = (name, json.dumps(args, sort_keys=True, ensure_ascii=False))
            if sig in seen_calls and seen_calls[sig] != round_index and on_event:
                await on_event({
                    "type": "repeat_detected", "round": round_index,
                    "action_id": action_id, "previous_round": seen_calls[sig],
                })
            seen_calls[sig] = round_index

            start = time.monotonic()
            async with action_scope(action_id):
                try:
                    result = await self._executor.execute(name, args)
                    is_error = False
                except Exception as exc:  # noqa: BLE001 - 工具异常作为错误观察回传，循环继续
                    result = f"工具执行出错：{exc}"
                    is_error = True
            duration_ms = int((time.monotonic() - start) * 1000)

            if on_event:
                await on_event({
                    "type": "observation",
                    "round": round_index,
                    "action_id": action_id,
                    "name": name,
                    "summary": result[:_SUMMARY_LEN],
                    "raw": result[:_RAW_LEN],
                    "is_error": is_error,
                    "duration_ms": duration_ms,
                })
            return result

        # delegate 并行执行
        if delegate_indices:
            gathered = await asyncio.gather(*[run_one(tool_calls[i]) for i in delegate_indices])
            for i, result in zip(delegate_indices, gathered):
                results[i] = result

        # 其余顺序执行
        for i, tc in enumerate(tool_calls):
            if i not in delegate_indices:
                results[i] = await run_one(tc)

        # 按原顺序追加 tool 结果（超长截断，避免上下文爆掉）
        for i, tc in enumerate(tool_calls):
            content = results[i]
            if len(content) > _TOOL_RESULT_LEN:
                content = content[:_TOOL_RESULT_LEN] + "\n…（工具输出过长，已截断）"
            conversation.append({"role": "tool", "tool_call_id": tc["id"], "content": content})

    @staticmethod
    def _parse_args(tc: dict) -> dict:
        """解析工具调用参数（容错：非法 JSON 返回空字典；兼容参数被二次包裹）。

        DeepSeek V4 等模型有时把整个参数对象二次包裹进 arguments/args 键
        （甚至再转成 JSON 字符串），此处解包还原成真正的参数字典。
        """
        try:
            args = json.loads(tc["function"]["arguments"] or "{}")
        except json.JSONDecodeError:
            return {}
        if not isinstance(args, dict):
            return {}
        if len(args) == 1:
            key, val = next(iter(args.items()))
            if key in ("arguments", "args"):
                if isinstance(val, dict):
                    return val
                if isinstance(val, str):
                    try:
                        parsed = json.loads(val)
                        if isinstance(parsed, dict):
                            return parsed
                    except json.JSONDecodeError:
                        pass
        return args
