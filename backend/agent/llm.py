"""LLM 客户端封装（OpenAI 兼容）。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from openai import AsyncOpenAI

# token 回调：接收一个文本增量
TokenCallback = Callable[[str], Awaitable[None]]


class LLMClient:
    """基于 AsyncOpenAI 的异步客户端，适配任意 OpenAI 兼容端点。

    属性:
        _client: 底层 AsyncOpenAI 实例。
    """

    def __init__(self, base_url: str, api_key: str) -> None:
        """初始化客户端。

        参数:
            base_url: OpenAI 兼容端点地址。
            api_key: API 密钥（明文，由调用方解密后传入）。
        """
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key)

    async def chat(
        self,
        model: str,
        messages: list[dict],
        tools: list[dict] | None = None,
        on_token: TokenCallback | None = None,
    ) -> dict:
        """一次流式对话，返回累积的文本与工具调用。

        参数:
            model: 模型名。
            messages: 对话消息列表。
            tools: OpenAI function calling 工具定义（可选）。
            on_token: 文本增量回调（流式推送）。

        返回:
            {"content": str, "tool_calls": [{"id","type","function":{"name","arguments"}}]}
        """
        kwargs: dict = {"model": model, "messages": messages, "stream": True}
        if tools:
            kwargs["tools"] = tools
        stream = await self._client.chat.completions.create(**kwargs)

        content_parts: list[str] = []
        # index -> 累积的工具调用
        tool_calls: dict[int, dict] = {}
        # 兜底 index：部分 provider 流式不返回 index，用顺序追加，避免多个调用合并错乱
        _next_index = 0

        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta is None:
                continue
            if delta.content:
                content_parts.append(delta.content)
                if on_token:
                    await on_token(delta.content)
            if delta.tool_calls:
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx is None:
                        # 无 index 时：优先按 id 匹配已有调用，否则顺序追加新调用
                        idx = None
                        if tc.id:
                            for k, v in tool_calls.items():
                                if v["id"] == tc.id:
                                    idx = k
                                    break
                        if idx is None:
                            idx = _next_index
                            _next_index += 1
                    entry = tool_calls.setdefault(
                        idx,
                        {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
                    )
                    if tc.id:
                        entry["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            entry["function"]["name"] = tc.function.name
                        if tc.function.arguments:
                            entry["function"]["arguments"] += tc.function.arguments

        return {"content": "".join(content_parts), "tool_calls": list(tool_calls.values())}
