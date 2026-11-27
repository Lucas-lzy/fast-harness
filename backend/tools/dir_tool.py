"""目录操作工具。"""

from __future__ import annotations

import shutil
from pathlib import Path

from backend.tools.base import Tool


class DirTool(Tool):
    """目录操作：创建 / 删除 / 改名。"""

    name = "directory"
    description = "目录操作：创建目录、删除目录、改目录名。"
    parameters = {
        "type": "object",
        "properties": {
            "operation": {"type": "string", "enum": ["create", "delete", "rename"], "description": "操作类型，必填：create=创建 / delete=删除 / rename=改名"},
            "path": {"type": "string", "description": "目录路径（相对路径基于工作空间）"},
            "new_path": {"type": "string", "description": "新路径（rename 时用）"},
        },
        "required": ["operation", "path"],
    }

    async def execute(self, operation: str, path: str, new_path: str | None = None) -> str:
        """执行目录操作（path 为已解析的绝对路径）。"""
        p = Path(path)
        if operation == "create":
            p.mkdir(parents=True, exist_ok=True)
            return f"已创建目录 {p}"
        if operation == "delete":
            shutil.rmtree(p)
            return f"已删除目录 {p}"
        if operation == "rename":
            target = Path(new_path) if new_path else p
            p.rename(target)
            return f"已改名 {p} -> {target}"
        return f"未知操作: {operation}"
