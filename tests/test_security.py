"""安全层单元测试：危险指令、授权目录、工具执行器。"""

from __future__ import annotations

import asyncio
from pathlib import Path
from tempfile import mkdtemp

from backend.agent.tool_executor import ToolExecutor
from backend.security.authorized_dir import AuthorizedDirGuard
from backend.security.danger_command import DangerCommandFilter
from backend.tools import build_basic_tools


def test_danger_command_filter():
    df = DangerCommandFilter()
    assert df.is_dangerous("format c:")
    assert df.is_dangerous("del /s /q *.*")
    assert df.is_dangerous("shutdown /s")
    assert not df.is_dangerous("echo hello")
    assert not df.is_dangerous("dir")


def test_authorized_dir_guard(tmp_path):
    g = AuthorizedDirGuard([str(tmp_path)])
    assert g.is_allowed(str(tmp_path / "x.txt"))
    assert g.is_allowed(str(tmp_path / "sub" / "y.txt"))
    assert not g.is_allowed("C:/Windows/System32")
    # add_dir 后生效
    outside = tmp_path / ".." / "outside"
    g.add_dir(str(outside))
    assert g.is_allowed(str(outside / "z.txt"))


def test_executor_path_outside_confirm_and_folder_level(tmp_path, venv_manager):
    """越界路径触发确认；永久允许授权所在目录（文件夹级）。"""
    outside = Path(mkdtemp())  # 独立目录，在 tmp_path（授权目录）之外
    calls = []

    async def confirm(kind, desc, opts, detail=None):
        calls.append(kind)
        return "allow_permanent"

    async def persist(path):
        pass

    ex = ToolExecutor(build_basic_tools(str(tmp_path), venv_manager), str(tmp_path), [str(tmp_path)], confirm, persist)

    # 第一次：越界 → 确认 + 永久允许
    asyncio.run(ex.execute("file", {"operation": "write", "path": str(outside / "a.txt"), "content": "x"}))
    assert calls == ["path_outside"]
    # 第二次：同目录另一文件，不应再确认
    asyncio.run(ex.execute("file", {"operation": "write", "path": str(outside / "b.txt"), "content": "x"}))
    assert calls == ["path_outside"], "文件夹级授权后不应再确认"


def test_executor_high_risk_and_danger(tmp_path, venv_manager):
    calls = []

    async def confirm(kind, desc, opts, detail=None):
        calls.append(kind)
        return "deny"

    ex = ToolExecutor(build_basic_tools(str(tmp_path), venv_manager), str(tmp_path), [str(tmp_path)], confirm)
    # 高风险 python → 确认(deny)
    r = asyncio.run(ex.execute("python", {"code": "print(1)"}))
    assert "拒绝" in r
    # 危险指令 → 拦截（在确认之前）
    r2 = asyncio.run(ex.execute("cli", {"command": "format c:"}))
    assert "拦截" in r2
    assert calls == ["high_risk"], "危险指令应在确认前拦截"
