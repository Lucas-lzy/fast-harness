"""Python 代码执行工具（动态 venv）。"""

from __future__ import annotations

import asyncio

from backend.tools.base import Tool
from backend.tools.venv_manager import DynamicVenvManager


class PythonTool(Tool):
    """在独立虚拟环境中执行 Python 代码，返回 print 输出。"""

    name = "python"
    description = "在独立虚拟环境中执行 Python 代码，返回代码 print 的内容。"
    parameters = {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "要执行的 Python 代码"},
        },
        "required": ["code"],
    }

    def __init__(self, venv_manager: DynamicVenvManager, timeout: float = 120.0) -> None:
        """初始化工具。

        参数:
            venv_manager: 动态 venv 管理器。
            timeout: 执行超时（秒）。
        """
        self._venv_manager = venv_manager
        self._timeout = timeout

    async def execute(self, code: str) -> str:
        """执行代码（阻塞的 venv 克隆/子进程放到线程池）。"""
        return await asyncio.to_thread(self._venv_manager.execute, code, self._timeout)
