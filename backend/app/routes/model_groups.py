"""模型组 REST 路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.app.services.model_group_service import ModelGroupService
from backend.models.model_group import ModelGroup

router = APIRouter(prefix="/api/model-groups", tags=["model-groups"])


@router.get("")
def list_groups() -> list[ModelGroup]:
    """列出全部模型组（api_key 脱敏）。"""
    return ModelGroupService().list()


@router.post("")
def create_group(group: ModelGroup) -> ModelGroup:
    """创建模型组。"""
    return ModelGroupService().create(group)


@router.get("/{group_id}")
def get_group(group_id: str) -> ModelGroup:
    """按 id 取模型组。"""
    group = ModelGroupService().get(group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="模型组不存在")
    return group


@router.put("/{group_id}")
def update_group(group_id: str, group: ModelGroup) -> ModelGroup:
    """更新模型组。"""
    updated = ModelGroupService().update(group_id, group)
    if updated is None:
        raise HTTPException(status_code=404, detail="模型组不存在")
    return updated


@router.delete("/{group_id}")
def delete_group(group_id: str) -> dict:
    """删除模型组。"""
    ModelGroupService().delete(group_id)
    return {"ok": True}


@router.post("/{group_id}/enable")
def enable_group(group_id: str) -> dict:
    """启用该模型组（同时禁用其余，保证唯一启用）。"""
    if not ModelGroupService().enable(group_id):
        raise HTTPException(status_code=404, detail="模型组不存在")
    return {"ok": True}
