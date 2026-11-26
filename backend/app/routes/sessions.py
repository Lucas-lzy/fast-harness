"""会话 REST 路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.app.services.session_service import SessionService
from backend.models.session import Session

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.get("")
def list_sessions(lead_agent_id: str | None = None) -> list[Session]:
    """列出会话（可按 lead agent 过滤）。"""
    return SessionService().list(lead_agent_id)


@router.post("")
def create_session(payload: dict) -> Session:
    """创建会话。payload: {lead_agent_id, title?}"""
    return SessionService().create(payload.get("lead_agent_id", ""), payload.get("title", "新会话"))


@router.get("/{session_id}")
def get_session(session_id: str) -> Session:
    """按 id 取会话。"""
    session = SessionService().get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return session


@router.delete("/{session_id}")
def delete_session(session_id: str) -> dict:
    """删除会话。"""
    SessionService().delete(session_id)
    return {"ok": True}
