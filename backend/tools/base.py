"""工具抽象基类。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Tool(ABC):
    """所有工具（内置 / MCP）的统一抽象。

    子类需定义 name / description / parameters，并实现 execute。
    """

    # 工具名（function calling 的 name，唯一）
    name: str = ""
    # 工具描述（供 LLM 判断何时调用）
    description: str = ""
    # 参数 JSON Schema
    parameters: dict = {}
    # 是否高风险（调用前需用户确认）
    is_high_risk: bool = False

    def to_openai_format(self) -> dict:
        """转成 OpenAI function calling 的 tools 定义。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @abstractmethod
    async def execute(self, **kwargs: Any) -> str:
        """执行工具。

        参数:
            kwargs: 由 LLM 依据 parameters schema 生成的调用参数。

        返回:
            结果文本（会作为 tool result 回传给 LLM）。
        """
        raise NotImplementedError
