"""安全层单元测试：危险指令、授权目录。"""

from __future__ import annotations

from backend.security.authorized_dir import AuthorizedDirGuard
from backend.security.danger_command import DangerCommandFilter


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
