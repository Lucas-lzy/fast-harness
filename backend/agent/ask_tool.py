"""反问工具：lead 向用户澄清问题。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from backend.tools.base import Tool

# 反问回调：接收 (question, options, recommendation)，返回用户答案
AskCallback = Callable[[str, list[str], str], Awaitable[str]]


class AskTool(Tool):
    """当需要用户澄清或补充信息时，反问用户，给出选项与推荐。"""

    name = "ask"
    description = "当需要用户澄清或补充信息时，反问用户，给出选项与推荐。"
    parameters = {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": "要问用户的问题"},
            "options": {"type": "array", "items": {"type": "string"}, "description": "给用户的选项列表"},
            "recommendation": {"type": "string", "description": "推荐选项（可选）"},
        },
        "required": ["question"],
    }

    def __init__(self, ask_callback: AskCallback) -> None:
        """初始化反问工具。

        参数:
            ask_callback: 反问回调（发送 ask_request 并等待用户答复）。
        """
        self._ask = ask_callback

    async def execute(
        self,
        question: str,
        options: list[str] | None = None,
        recommendation: str | None = None,
    ) -> str:
        """反问用户，返回用户答案。"""
        return await self._ask(question, options or [], recommendation or "")
