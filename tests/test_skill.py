"""Skill 业务单元测试。"""

from __future__ import annotations

import json
from pathlib import Path

from backend.app.services.skill_service import SkillService
from backend.models.skill import Skill


def test_skill_service(storage, tmp_path):
    """Skill CRUD + 授权查询。"""
    svc = SkillService(storage=storage, data_dir=tmp_path)
    s = svc.create(Skill(name="greeting", description="问候", instructions="你是问候 skill"))
    assert svc.get(s.id).name == "greeting"
    assert svc.get_by_name("greeting").id == s.id

    # 默认授权全部
    assert [x.name for x in svc.list_for_lead("lead-1")] == ["greeting"]

    # 限制授权
    svc.create(Skill(name="secret", description="x", instructions="y", authorized_lead_agent_ids=["lead-2"]))
    names = [x.name for x in svc.list_for_lead("lead-1")]
    assert "greeting" in names and "secret" not in names

    svc.delete(s.id)
    assert svc.get(s.id) is None


def test_skill_import(storage, tmp_path):
    """目录导入：skill.json + instructions.md + scripts/。"""
    svc = SkillService(storage=storage, data_dir=tmp_path)
    pkg = tmp_path / "mypkg"
    (pkg / "scripts").mkdir(parents=True)
    (pkg / "skill.json").write_text(
        json.dumps({"name": "imp", "description": "导入的", "author": "me", "version": "1.0"}),
        encoding="utf-8",
    )
    (pkg / "instructions.md").write_text("你是导入的 skill", encoding="utf-8")
    (pkg / "scripts" / "run.py").write_text("print('hi')", encoding="utf-8")

    s = svc.import_skill(str(pkg))
    assert s.name == "imp"
    assert s.instructions == "你是导入的 skill"
    assert (Path(svc.get(s.id).scripts_dir) / "scripts" / "run.py").exists()
