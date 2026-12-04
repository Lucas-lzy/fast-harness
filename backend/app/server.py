"""FastAPI 应用与路由入口。

- 提供后端 API 与 WebSocket 对话。
- 托管前端 build 产物（frontend/dist），使 ``python main.py`` 单命令即可运行。
"""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.app.routes import lead_agents, mcp_servers, model_groups, sessions, settings, skills, system
from backend.app.ws import router as ws_router
from backend.app.ws_skill import router as ws_skill_router
from backend.app.version import __version__ as APP_VERSION

# 应用版本号（单一来源 backend/app/version.py），用于健康探针展示

# 创建 FastAPI 应用实例
app = FastAPI(title="fast-harness", version=APP_VERSION)


@app.get("/api/health")
def health() -> dict:
    """健康探针：返回服务状态与版本。"""
    return {"status": "ok", "version": APP_VERSION}


# ---- 注册业务路由与 WebSocket ----
app.include_router(model_groups.router)
app.include_router(lead_agents.router)
app.include_router(sessions.router)
app.include_router(skills.router)
app.include_router(mcp_servers.router)
app.include_router(settings.router)
app.include_router(system.router)
app.include_router(ws_router)
app.include_router(ws_skill_router)


# ---- 托管前端 build 产物（须在 /api 路由之后挂载，避免覆盖） ----

# 前端 build 产物目录：开发模式取 <项目根>/frontend/dist；打包模式取 PyInstaller 资源目录
if getattr(sys, "_MEIPASS", None):
    _FRONTEND_DIST: Path = Path(sys._MEIPASS) / "frontend" / "dist"
else:
    _FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

if _FRONTEND_DIST.exists():
    # html=True：根路径 "/" 返回 index.html，静态资源（js/css）按路径返回
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIST), html=True), name="frontend")
