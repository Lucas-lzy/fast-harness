"""pytest 共享夹具。"""

from __future__ import annotations

import pytest

from backend.infra.storage import Storage


@pytest.fixture
def storage(tmp_path):
    """临时 SQLite 存储（已建表）。"""
    s = Storage(tmp_path / "test.db")
    s.init_schema()
    return s


@pytest.fixture
def venv_manager(tmp_path):
    """空模板的动态 venv 管理器（不装重依赖，加速测试）。"""
    from backend.tools.venv_manager import DynamicVenvManager

    m = DynamicVenvManager(base_dir=tmp_path / "venvs")
    m.ensure_template(packages=[])
    return m
