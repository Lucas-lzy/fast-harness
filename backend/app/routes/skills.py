"""Skill REST 路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.agent.model_router import ModelRouter
from backend.agent.skill_builder import SkillBuilder
from backend.app.services.model_group_service import ModelGroupService
from backend.app.services.skill_service import SkillService
from backend.models.skill import Skill

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.get("")
def list_skills() -> list[Skill]:
    """列出全部 skill。"""
    return SkillService().list()


@router.post("")
def create_skill(skill: Skill) -> Skill:
    """创建 skill。"""
    return SkillService().create(skill)


@router.post("/generate")
def generate_skill(payload: dict) -> Skill:
    """根据自然语言描述生成 skill 草稿（不入库）。"""
    import asyncio

    description = payload.get("description", "")
    if not description:
        raise HTTPException(status_code=400, detail="缺少 description")
    builder = SkillBuilder(ModelRouter(ModelGroupService()))
    return asyncio.run(builder.generate(description))


@router.post("/import")
def import_skill(payload: dict) -> Skill:
    """导入 skill 包（目录路径）。payload: {package_dir}"""
    package_dir = payload.get("package_dir", "")
    if not package_dir:
        raise HTTPException(status_code=400, detail="缺少 package_dir")
    return SkillService().import_skill(package_dir)


@router.get("/{skill_id}")
def get_skill(skill_id: str) -> Skill:
    """按 id 取 skill。"""
    skill = SkillService().get(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="skill 不存在")
    return skill


@router.delete("/{skill_id}")
def delete_skill(skill_id: str) -> dict:
    """删除 skill。"""
    SkillService().delete(skill_id)
    return {"ok": True}
