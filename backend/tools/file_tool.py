"""文件操作工具。"""

from __future__ import annotations

from pathlib import Path

from backend.tools.base import Tool
from backend.tools import doc_io

# read 单次返回的最大字符数（超大文件截断，避免内存/上下文暴涨）
_MAX_READ_CHARS = 50000
# find 单次返回的最大文件数
_MAX_FIND_RESULTS = 200


class FileTool(Tool):
    """文件操作：读取 / 写入 / 创建 / 查找 / 删除 / 改名。"""

    name = "file"
    description = "文件操作：读取、写入、创建、按文件名通配符查找、删除、改名文件。写入支持 txt/md/pdf/word(docx)/excel(xlsx)/ppt(pptx) 等格式，写任何文件（含文档）都请用本工具，不要用 python 代码写文件。"
    parameters = {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "enum": ["read", "write", "create", "find", "delete", "rename"],
                "description": "操作类型，必填：read=读取 / write=写入 / create=创建 / find=查找 / delete=删除 / rename=改名",
            },
            "path": {"type": "string", "description": "文件路径（相对路径基于工作空间）"},
            "content": {"type": "string", "description": "写入内容（write 时用）"},
            "new_path": {"type": "string", "description": "新路径（rename 时用）"},
            "pattern": {"type": "string", "description": "文件名通配符（find 时用，如 *.py）"},
        },
        "required": ["operation", "path"],
    }

    async def execute(
        self,
        operation: str,
        path: str,
        content: str | None = None,
        new_path: str | None = None,
        pattern: str | None = None,
    ) -> str:
        """执行文件操作（path 为已解析的绝对路径）。"""
        p = Path(path)
        if operation == "read":
            text = doc_io.read_file(str(p))
            if len(text) > _MAX_READ_CHARS:
                return text[:_MAX_READ_CHARS] + "\n…（文件过大，已截断）"
            return text
        if operation == "write":
            doc_io.write_file(str(p), content or "")
            return f"已写入 {p}"
        if operation == "create":
            p.parent.mkdir(parents=True, exist_ok=True)
            p.touch(exist_ok=True)
            return f"已创建 {p}"
        if operation == "find":
            base = p if p.is_dir() else p.parent
            matches = sorted(str(x) for x in base.rglob(pattern or "*") if x.is_file())
            if len(matches) > _MAX_FIND_RESULTS:
                return "\n".join(matches[:_MAX_FIND_RESULTS]) + f"\n…（共 {len(matches)} 个文件，仅显示前 {_MAX_FIND_RESULTS} 个）"
            return "\n".join(matches) if matches else "(无匹配文件)"
        if operation == "delete":
            p.unlink()
            return f"已删除 {p}"
        if operation == "rename":
            target = Path(new_path) if new_path else p
            p.rename(target)
            return f"已改名 {p} -> {target}"
        return f"未知操作: {operation}"
