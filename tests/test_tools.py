"""工具层单元测试：file / directory / cli / python。"""

from __future__ import annotations

import asyncio

from backend.tools.cli_tool import CliTool
from backend.tools.dir_tool import DirTool
from backend.tools.file_tool import FileTool
from backend.tools.python_tool import PythonTool


def _run(coro):
    return asyncio.run(coro)


def test_file_write_read_find(tmp_path):
    ft = FileTool()
    _run(ft.execute("write", str(tmp_path / "a.txt"), content="hello"))
    assert "hello" in _run(ft.execute("read", str(tmp_path / "a.txt")))
    _run(ft.execute("write", str(tmp_path / "b.py"), content="print(1)"))
    found = _run(ft.execute("find", str(tmp_path), pattern="*.py"))
    assert "b.py" in found


def test_dir_create(tmp_path):
    dt = DirTool()
    _run(dt.execute("create", str(tmp_path / "sub")))
    assert (tmp_path / "sub").is_dir()


def test_cli_echo(tmp_path):
    out = _run(CliTool(str(tmp_path)).execute("echo hello-cli"))
    assert "hello-cli" in out


def test_python_dynamic_venv(venv_manager):
    out = _run(PythonTool(venv_manager).execute("print(6*7)"))
    assert "42" in out
