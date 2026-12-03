"""动态虚拟环境管理：模板 venv 准备、克隆、销毁、执行 python 代码。

- 模板 venv 预设基础依赖，执行时从模板复制出临时 venv，用完销毁。
- 仅返回代码 print 的内容（stdout）。
- 注：virtualenv 21 已移除 ``--clone``，改用 stdlib venv + ``shutil.copytree`` 复制目录，
  在 Windows 下 venv 通过相对位置解析 site-packages，复制后可直接运行。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

# 模板 venv 预设的基础依赖（方便用户/agent 的 python 代码直接 import）
TEMPLATE_PACKAGES: list[str] = [
    "requests",
    "httpx",
    "pandas",
    "numpy",
    "python-dotenv",
    "beautifulsoup4",
    "openpyxl",
    "python-docx",
    "python-pptx",
    "reportlab",
]


class DynamicVenvManager:
    """管理动态 venv：从模板复制、执行代码、销毁。"""

    def __init__(self, base_dir: Path | None = None) -> None:
        """初始化管理器。

        参数:
            base_dir: venv 存放目录；缺省为 ``~/.fastharness/venvs``。
        """
        self.base_dir: Path = base_dir or (Path.home() / ".fastharness" / "venvs")
        self.template_dir: Path = self.base_dir / "template"

    def ensure_template(self, packages: list[str] | None = None) -> Path:
        """确保模板 venv 存在（含预设依赖）；已存在则跳过。

        参数:
            packages: 预设依赖列表；缺省用 TEMPLATE_PACKAGES。

        返回:
            模板 venv 路径。
        """
        marker = self.template_dir / "Scripts" / "python.exe"
        if not marker.exists():
            self._create_template(packages if packages is not None else TEMPLATE_PACKAGES)
        return self.template_dir

    def _create_template(self, packages: list[str]) -> None:
        """创建模板 venv 并安装预设依赖。"""
        self.base_dir.mkdir(parents=True, exist_ok=True)
        base_python = self._base_python()
        if not base_python:
            raise RuntimeError("未找到可用的 Python 来创建虚拟环境")
        subprocess.run([base_python, "-m", "venv", str(self.template_dir)], check=True)
        if packages:
            python = self.template_dir / "Scripts" / "python.exe"
            subprocess.run(
                [str(python), "-m", "pip", "install", "--quiet", *packages],
                check=True,
            )

    @staticmethod
    def _base_python() -> str:
        """返回用于创建 venv 的 Python：开发模式用当前解释器，打包模式用系统 Python。"""
        if not getattr(sys, "frozen", False):
            return sys.executable
        return shutil.which("python") or shutil.which("python3") or ""

    def _clone(self) -> Path:
        """从模板复制一个临时 venv，返回其路径。"""
        self.ensure_template()
        env_dir = self.base_dir / f"run-{uuid.uuid4().hex}"
        shutil.copytree(self.template_dir, env_dir)
        return env_dir

    def execute(self, code: str, timeout: float = 120.0) -> str:
        """在临时 venv 中执行 python 代码，返回 print 输出（stdout）。

        参数:
            code: 要执行的 Python 代码。
            timeout: 执行超时（秒），防止无限循环挂起。

        返回:
            代码 print 的内容；执行失败时返回退出码与错误信息；超时返回提示。
        """
        env_dir = self._clone()
        try:
            python = env_dir / "Scripts" / "python.exe"
            # 把代码写入临时脚本后执行，避免命令行转义问题
            fd, script_path = tempfile.mkstemp(suffix=".py", prefix="fhpy")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(code)
                # 强制子进程输出 UTF-8，并以 UTF-8 + 容错解码，避免 GBK 解码错误
                env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
                try:
                    proc = subprocess.run(
                        [str(python), script_path],
                        capture_output=True,
                        encoding="utf-8",
                        errors="replace",
                        env=env,
                        timeout=timeout,
                    )
                except subprocess.TimeoutExpired:
                    return f"Python 代码执行超时（>{timeout:.0f}s），已终止"
                if proc.returncode == 0:
                    return proc.stdout
                return f"[退出码 {proc.returncode}]\n{proc.stderr or proc.stdout}"
            finally:
                os.unlink(script_path)
        finally:
            shutil.rmtree(env_dir, ignore_errors=True)
