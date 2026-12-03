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


@pytest.fixture
def client(tmp_path, monkeypatch):
    """使用临时数据目录的 FastAPI TestClient（避免污染真实 ~/.fastharness）。

    路由/服务层无依赖注入，直接实例化 Storage()/default_data_dir()，因此通过
    monkeypatch 把各模块引用的 default_data_dir 指向临时目录。
    """
    import backend.infra.storage as storage_mod
    import backend.app.services.lead_agent_service as las_mod
    import backend.app.services.skill_service as ss_mod
    import backend.app.routes.system as sys_mod

    data_dir = tmp_path / "data"

    def _fake_data_dir():
        return data_dir

    for mod in (storage_mod, las_mod, ss_mod, sys_mod):
        monkeypatch.setattr(mod, "default_data_dir", _fake_data_dir)

    storage_mod.Storage().init_schema()

    from fastapi.testclient import TestClient
    from backend.app.server import app

    return TestClient(app)
