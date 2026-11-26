"""授权目录校验。"""

from __future__ import annotations

import os
from pathlib import Path


class AuthorizedDirGuard:
    """判断某个路径是否在 lead agent 的授权目录内（含子路径）。"""

    def __init__(self, authorized_dirs: list[str]) -> None:
        """初始化守卫。

        参数:
            authorized_dirs: 授权目录路径列表。
        """
        self._dirs = [self._norm(Path(d).resolve()) for d in authorized_dirs if d]

    @staticmethod
    def _norm(p: Path) -> str:
        """路径归一化（Windows 大小写不敏感）。"""
        return os.path.normcase(str(p))

    def is_allowed(self, path: str) -> bool:
        """判断 path 是否在任一授权目录内（含子路径）。

        参数:
            path: 待校验路径。

        返回:
            True 表示允许访问。
        """
        target = self._norm(Path(path).resolve())
        return any(target == d or target.startswith(d + os.sep) for d in self._dirs)

    def add_dir(self, path: str) -> None:
        """把路径加入授权目录（去重）。用于路径越界时用户选择「永久允许」。"""
        d = self._norm(Path(path).resolve())
        if d not in self._dirs:
            self._dirs.append(d)
