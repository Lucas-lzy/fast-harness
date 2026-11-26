"""系统设置 REST 路由。"""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.services.settings_service import SettingsService

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings() -> dict:
    """读取全部配置。"""
    return SettingsService().get_all()


@router.post("")
def set_setting(payload: dict) -> dict:
    """写入一个配置。payload: {key, value}"""
    SettingsService().set(payload.get("key", ""), payload.get("value", ""))
    return {"ok": True}
