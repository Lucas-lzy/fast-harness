"""Lead agent REST 路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.app.services.lead_agent_service import LeadAgentService
from backend.models.lead_agent import LeadAgent

router = APIRouter(prefix="/api/lead-agents", tags=["lead-agents"])


@router.get("")
def list_agents() -> list[LeadAgent]:
    """列出全部 lead agent。"""
    return LeadAgentService().list()


@router.post("")
def create_agent(agent: LeadAgent) -> LeadAgent:
    """创建 lead agent。"""
    return LeadAgentService().create(agent)


@router.get("/{agent_id}")
def get_agent(agent_id: str) -> LeadAgent:
    """按 id 取 lead agent。"""
    agent = LeadAgentService().get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="lead agent 不存在")
    return agent


@router.put("/{agent_id}")
def update_agent(agent_id: str, agent: LeadAgent) -> LeadAgent:
    """更新 lead agent。"""
    updated = LeadAgentService().update(agent_id, agent)
    if updated is None:
        raise HTTPException(status_code=404, detail="lead agent 不存在")
    return updated


@router.delete("/{agent_id}")
def delete_agent(agent_id: str) -> dict:
    """删除 lead agent；内置 agent 拒绝删除。"""
    try:
        LeadAgentService().delete(agent_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True}
