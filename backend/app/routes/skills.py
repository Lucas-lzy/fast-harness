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
def generate_skill(payload: dict) -> dict:
    """根据名称+作用生成 md 格式的 skill 指令（不入库）。"""
    import asyncio

    name = payload.get("name", "")
    description = payload.get("description", "")
    if not name or not description:
        raise HTTPException(status_code=400, detail="缺少 name 或 description")
    builder = SkillBuilder(ModelRouter(ModelGroupService()))
    instructions = asyncio.run(builder.generate_instructions(name, description))
    return {"instructions": instructions}


@router.post("/import")
def import_skill(payload: dict) -> Skill:
    """导入 skill 包（目录路径）。payload: {package_dir}"""
    package_dir = payload.get("package_dir", "")
    if not package_dir:
        raise HTTPException(status_code=400, detail="缺少 package_dir")
    try:
        return SkillService().import_skill(package_dir)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/{skill_id}")
def get_skill(skill_id: str) -> Skill:
    """按 id 取 skill。"""
    skill = SkillService().get(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="skill 不存在")
    return skill


@router.put("/{skill_id}")
def update_skill(skill_id: str, skill: Skill) -> Skill:
    """更新 skill。"""
    updated = SkillService().update(skill_id, skill)
    if updated is None:
        raise HTTPException(status_code=404, detail="skill 不存在")
    return updated


@router.post("/{skill_id}/publish")
def publish_skill(skill_id: str, payload: dict) -> dict:
    """发布 skill：设置授权给哪些 lead agent（空=默认全部）。"""
    skill = SkillService().get(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="skill 不存在")
    skill.authorized_lead_agent_ids = payload.get("authorized_lead_agent_ids", [])
    SkillService().update(skill_id, skill)
    return {"ok": True}


@router.delete("/{skill_id}")
def delete_skill(skill_id: str) -> dict:
    """删除 skill。"""
    SkillService().delete(skill_id)
    return {"ok": True}


@router.get("/{skill_id}/files")
def list_files(skill_id: str) -> list[dict]:
    """列出 skill 目录下所有文件与目录（含空目录）。返回 [{path, is_dir}]。"""
    if SkillService().get(skill_id) is None:
        raise HTTPException(status_code=404, detail="skill 不存在")
    return SkillService().list_files(skill_id)


@router.get("/{skill_id}/file")
def read_file(skill_id: str, path: str) -> dict:
    """读取 skill 目录下的一个文本文件。"""
    if SkillService().get(skill_id) is None:
        raise HTTPException(status_code=404, detail="skill 不存在")
    try:
        return {"content": SkillService().read_file(skill_id, path)}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="文件不存在")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="无法读取该文件（可能不是文本文件）")


@router.post("/{skill_id}/file")
def write_file(skill_id: str, payload: dict) -> dict:
    """写入 skill 目录下的一个文件。payload: {path, content}"""
    if SkillService().get(skill_id) is None:
        raise HTTPException(status_code=404, detail="skill 不存在")
    try:
        SkillService().write_file(skill_id, payload.get("path", ""), payload.get("content", ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True}
