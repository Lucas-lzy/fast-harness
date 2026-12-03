"""应用入口：启动 FastAPI 后端与 pywebview 桌面壳。

FastAPI 同时托管后端 API 与前端 build 产物，桌面壳指向后端地址，
因此 ``python main.py`` 单命令即可运行（无需单独启动前端 dev server）。
"""

from __future__ import annotations

import os
import threading

import uvicorn
import webview

from backend.app.server import app
from backend.app.services.lead_agent_service import LeadAgentService
from backend.infra.storage import Storage

# 后端默认监听端口
DEFAULT_PORT = 8000


def _start_api(port: int) -> None:
    """在独立线程中启动 FastAPI（uvicorn）。

    参数:
        port: 监听端口。
    """
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


def _init_storage() -> None:
    """初始化 SQLite：建库建表（幂等）+ 确保内置 lead agent 存在。"""
    Storage().init_schema()
    LeadAgentService().ensure_builtin()


def main() -> None:
    """应用入口：初始化存储、启动后端线程、启动桌面壳。"""
    # 1. 初始化数据库
    _init_storage()

    # 2. 启动 FastAPI 后端（后台守护线程，避免阻塞 GUI 主线程）
    port = int(os.environ.get("FAST_HARNESS_PORT", DEFAULT_PORT))
    api_thread = threading.Thread(target=_start_api, args=(port,), daemon=True)
    api_thread.start()

    # 3. 启动 pywebview 桌面壳，指向后端地址（后端同时服务 API 与前端）
    webview.create_window(
        title="fast-harness",
        url=f"http://127.0.0.1:{port}",
        width=1200,
        height=800,
        text_select=True,
    )
    webview.start()


if __name__ == "__main__":
    main()
