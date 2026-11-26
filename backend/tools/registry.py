"""工具注册表。"""

from __future__ import annotations

from backend.tools.base import Tool


class ToolRegistry:
    """管理工具集合：按名查询、列名、转 OpenAI tools 格式。"""

    def __init__(self, tools: list[Tool]) -> None:
        """初始化注册表。

        参数:
            tools: 工具实例列表；名称须唯一。
        """
        self._tools: dict[str, Tool] = {t.name: t for t in tools}

    def get(self, name: str) -> Tool | None:
        """按名取工具；不存在返回 None。"""
        return self._tools.get(name)

    def add(self, tool: Tool) -> None:
        """往注册表追加一个工具（按名覆盖）。"""
        self._tools[tool.name] = tool

    def names(self) -> list[str]:
        """返回全部工具名。"""
        return list(self._tools.keys())

    def to_openai_format(self) -> list[dict]:
        """返回全部工具的 OpenAI function calling 定义。"""
        return [t.to_openai_format() for t in self._tools.values()]
