"""服务层单元测试：模型组、lead agent。"""

from __future__ import annotations

import json
from pathlib import Path

from backend.app.services.lead_agent_service import LeadAgentService
from backend.app.services.model_group_service import ModelGroupService
from backend.app.services.session_service import SessionService
from backend.models.lead_agent import LeadAgent
from backend.models.model_group import ModelConfig, ModelGroup


def test_model_group_crud_encryption_and_unique_enable(storage):
    """模型组 CRUD + api_key 加密 + 唯一启用。"""
    mgs = ModelGroupService(storage=storage)

    # create 返回脱敏
    g = mgs.create(ModelGroup(name="g1", pro=ModelConfig(base_url="https://x/v1", api_key="sk-secret", model="m")))
    assert g.id
    assert g.pro.api_key == "", "create 应脱敏返回"

    # 库里是密文
    models = json.loads(mgs._get_row(g.id)["models"])
    assert models["pro"]["api_key"] != "sk-secret"

    # 启用后解密还原
    mgs.enable(g.id)
    assert mgs.get_enabled_decrypted().pro.api_key == "sk-secret"

    # 唯一启用
    g2 = mgs.create(ModelGroup(name="g2"))
    mgs.enable(g2.id)
    assert sum(1 for x in mgs.list() if x.enabled) == 1
    assert mgs.get_enabled_decrypted().name == "g2"


def test_model_group_update_keeps_key_when_empty(storage):
    """更新时 api_key 留空应沿用原值。"""
    mgs = ModelGroupService(storage=storage)
    g = mgs.create(ModelGroup(name="g", pro=ModelConfig(base_url="u", api_key="old-key", model="m")))
    # 更新：api_key 留空，改 model
    mgs.update(g.id, ModelGroup(name="g", pro=ModelConfig(base_url="u", api_key="", model="m2")))
    assert mgs.get_enabled_decrypted() is None  # 未启用
    mgs.enable(g.id)
    assert mgs.get_enabled_decrypted().pro.api_key == "old-key"
    assert mgs.get_enabled_decrypted().pro.model == "m2"


def test_session_service(storage):
    """会话 CRUD + 消息落盘。"""
    svc = SessionService(storage=storage)
    s = svc.create("lead-1", "新会话")
    assert s.id
    svc.save_messages(s.id, [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}], title="问候")
    got = svc.get(s.id)
    assert len(got.messages) == 2 and got.title == "问候"
    assert len(svc.list("lead-1")) == 1
    svc.delete(s.id)
    assert svc.get(s.id) is None


def test_lead_agent_workspace_named_by_name(storage, tmp_path):
    """工作空间按 agent 目录命名（agents/<名称>/workspace）+ 4 个配置文件；重名去重。"""
    las = LeadAgentService(storage=storage, data_dir=tmp_path)
    a = las.create(LeadAgent(name="我的助手"))
    assert Path(a.workspace).name == "workspace"
    assert Path(a.workspace).parent.name == "我的助手"
    assert Path(a.workspace).is_dir(), "工作空间目录应被创建"
    for f in ("AGENT.md", "SOUL.md", "PROFILE.md", "MEMORY.md"):
        assert (Path(a.workspace).parent / f).exists(), f"缺少 {f}"
    a2 = las.create(LeadAgent(name="我的助手"))
    assert Path(a2.workspace).parent.name != "我的助手", "重名应去重"
