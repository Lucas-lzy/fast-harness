"""CLI 命令执行工具。"""

from __future__ import annotations

import asyncio
from pathlib import Path

from backend.tools.base import Tool


class CliTool(Tool):
    """执行 CLI 命令（cmd 或 PowerShell），工作目录为 lead agent 工作空间。"""

    name = "cli"
    description = "执行 CLI 命令（cmd 或 PowerShell）。"
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "要执行的命令"},
            "shell": {"type": "string", "enum": ["cmd", "powershell"], "description": "shell 类型，默认 cmd"},
        },
        "required": ["command"],
    }

    def __init__(self, cwd: str, timeout: float = 120.0) -> None:
        """初始化工具。

        参数:
            cwd: 命令执行的工作目录（lead agent 工作空间）。
            timeout: 命令执行超时（秒），防止无限挂起。
        """
        self._cwd = cwd
        self._timeout = timeout

    async def execute(self, command: str, shell: str = "cmd") -> str:
        """执行命令，返回 stdout（失败时附 stderr；超时终止）。"""
        if shell == "powershell":
            cmd = ["powershell", "-NoProfile", "-Command", command]
        else:
            cmd = ["cmd", "/c", command]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(self._cwd),
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(), timeout=self._timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return f"命令执行超时（>{self._timeout:.0f}s），已终止"
        out_text = (out or b"").decode("utf-8", errors="replace")
        err_text = (err or b"").decode("utf-8", errors="replace")
        if proc.returncode == 0:
            return out_text
        return f"[退出码 {proc.returncode}]\n{err_text or out_text}"
