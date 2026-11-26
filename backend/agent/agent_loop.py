"""Agent 执行循环（ReAct：LLM 调用 → 工具调用 → 观察 → 循环）。

lead agent 与 sub agent 共用本循环；delegate 工具调用会并行执行。
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable

from backend.agent.llm import LLMClient
from backend.agent.model_router import ModelRouter
from backend.agent.tool_executor import ToolExecutor

# token 回调
TokenCallback = Callable[[str], Awaitable[None]]
# 工具调用回调（用于通知前端）：(工具名, 参数)
ToolCallCallback = Callable[[str, dict], Awaitable[None]]


class AgentLoop:
    """通用执行循环：循环调用 LLM，处理工具调用，流式输出最终结果。

    属性:
        _model_router: 模型路由。
        _executor: 工具执行器。
        _tier: 模型档位（pro / fast / vlm）。
    """

    def __init__(self, model_router: ModelRouter, executor: ToolExecutor, tier: str = "pro") -> None:
        """初始化循环。

        参数:
            model_router: 模型路由。
            executor: 工具执行器。
            tier: 模型档位。
        """
        self._model_router = model_router
        self._executor = executor
        self._tier = tier

    async def run(
        self,
        system_prompt: str,
        conversation: list[dict],
        on_token: TokenCallback,
        on_tool_call: ToolCallCallback | None = None,
    ) -> None:
        """执行一轮对话。

        参数:
            system_prompt: 系统提示词。
            conversation: 完整对话（不含 system），会被就地追加工具调用与结果。
            on_token: 文本增量回调。
            on_tool_call: 工具调用回调（可选）。
        """
        base_url, api_key, model = self._model_router.resolve(self._tier)
        llm = LLMClient(base_url, api_key)
        tools = self._executor.tool_formats()

        while True:
            messages = [{"role": "system", "content": system_prompt}, *conversation]
            resp = await llm.chat(model, messages, tools=tools, on_token=on_token)
            if not resp["tool_calls"]:
                return  # 纯文本答复，已流式输出

            conversation.append({
                "role": "assistant",
                "content": resp["content"] or None,
                "tool_calls": resp["tool_calls"],
            })
            await self._execute_tool_calls(resp["tool_calls"], conversation, on_tool_call)

    async def _execute_tool_calls(
        self,
        tool_calls: list[dict],
        conversation: list[dict],
        on_tool_call: ToolCallCallback | None,
    ) -> None:
        """执行一批工具调用：delegate 并行、其余顺序；结果按原顺序追加到 conversation。"""
        delegate_indices = [i for i, tc in enumerate(tool_calls) if tc["function"]["name"] == "delegate"]
        results: dict[int, str] = {}

        async def run_one(tc: dict) -> str:
            name = tc["function"]["name"]
            args = self._parse_args(tc)
            if on_tool_call:
                await on_tool_call(name, args)
            return await self._executor.execute(name, args)

        # delegate 并行执行
        if delegate_indices:
            gathered = await asyncio.gather(*[run_one(tool_calls[i]) for i in delegate_indices])
            for i, result in zip(delegate_indices, gathered):
                results[i] = result

        # 其余顺序执行
        for i, tc in enumerate(tool_calls):
            if i not in delegate_indices:
                results[i] = await run_one(tc)

        # 按原顺序追加 tool 结果
        for i, tc in enumerate(tool_calls):
            conversation.append({"role": "tool", "tool_call_id": tc["id"], "content": results[i]})

    @staticmethod
    def _parse_args(tc: dict) -> dict:
        """解析工具调用参数（容错：非法 JSON 返回空字典）。"""
        try:
            return json.loads(tc["function"]["arguments"] or "{}")
        except json.JSONDecodeError:
            return {}
