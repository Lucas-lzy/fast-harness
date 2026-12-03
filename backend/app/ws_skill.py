"""Skill 调试 WebSocket：运行 skill agent，流式输出 token 与工具调用。"""

from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.agent.agent_loop import AgentLoop
from backend.agent.events import EventSink
from backend.agent.model_router import ModelRouter
from backend.agent.tool_executor import ToolExecutor
from backend.app.services.model_group_service import ModelGroupService
from backend.app.services.skill_service import SkillService
from backend.infra.storage import default_data_dir
from backend.tools import build_basic_tools
from backend.tools.venv_manager import DynamicVenvManager

router = APIRouter()

_venv_manager = DynamicVenvManager()


@router.websocket("/ws/skill-debug")
async def ws_skill_debug(websocket: WebSocket) -> None:
    """skill 调试：顺序跑 skill agent，流式回传 token / tool_call。"""
    await websocket.accept()

    # 时间线事件汇聚点
    sink = EventSink(websocket.send_json)

    skill_service = SkillService()
    model_router = ModelRouter(ModelGroupService())
    conversation: list[dict] = []
    current_skill_id: str | None = None
    pending: dict[str, asyncio.Future] = {}
    pending_ask: dict[str, asyncio.Future] = {}
    user_queue: asyncio.Queue = asyncio.Queue()

    async def confirm(kind: str, description: str, options: list[str], detail: dict | None = None) -> str:
        cid = uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        pending[cid] = fut
        await websocket.send_json({
            "type": "confirm_request", "id": cid, "kind": kind,
            "title": "路径越界确认" if kind == "path_outside" else "高风险操作确认",
            "description": description, "options": options, "detail": detail or {},
        })
        try:
            return await fut
        finally:
            pending.pop(cid, None)

    async def ask(question: str, options: list[str], recommendation: str) -> str:
        cid = uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        pending_ask[cid] = fut
        await websocket.send_json({"type": "ask_request", "id": cid, "question": question, "options": options, "recommendation": recommendation})
        try:
            return await fut
        finally:
            pending_ask.pop(cid, None)

    async def runner() -> None:
        nonlocal current_skill_id
        while True:
            msg = await user_queue.get()
            skill_id = msg.get("skill_id", "")
            instruction = msg.get("instruction", "")
            skill = skill_service.get(skill_id)
            if skill is None:
                await websocket.send_json({"type": "error", "message": "skill 不存在"})
                continue

            # 切换 skill 时重置对话
            if skill_id != current_skill_id:
                conversation[:] = []
                current_skill_id = skill_id

            # workspace = skill 资源包根目录（agent 只能在此包内写文件）
            workspace = Path(skill.scripts_dir) if skill.scripts_dir else (default_data_dir() / "skills" / skill.id)
            workspace.mkdir(parents=True, exist_ok=True)
            # 确保 temp/ 等子目录存在（含历史 skill 补齐）
            for sub in ("scripts", "references", "assets", "temp"):
                (workspace / sub).mkdir(parents=True, exist_ok=True)

            async def persist_dir(path: str) -> None:
                pass  # 调试模式不持久化授权目录

            registry = build_basic_tools(str(workspace), _venv_manager)
            executor = ToolExecutor(registry, str(workspace), [str(workspace)], confirm, persist_dir, deny_write_outside=True)
            loop = AgentLoop(model_router, executor, "pro")
            # 注入工作目录约定：临时文件进 temp/，成品落资源包对应位置，禁止越界写文件
            workspace_guidance = (
                f"\n\n## 工作目录约定\n"
                f"当前 skill 资源包目录：{workspace}\n"
                f"- 所有临时/中间文件一律写入 {workspace}/temp/ 目录。\n"
                f"- 最终交付的 skill 内容写到资源包对应位置：SKILL.md 在包根、代码放 scripts/、文档放 references/、资源放 assets/。\n"
                f"- 不得在资源包目录之外生成任何文件；如需读取外部文件会向用户请求确认。\n"
            )
            system = (skill.instructions or "") + workspace_guidance

            conversation.append({"role": "user", "content": instruction})
            reply_parts: list[str] = []

            async def on_token(token: str) -> None:
                reply_parts.append(token)
                await sink.send({"type": "token", "content": token})

            try:
                await loop.run(system, conversation, on_token, on_event=sink.send)
                conversation.append({"role": "assistant", "content": "".join(reply_parts)})
                await websocket.send_json({"type": "done"})
            except Exception as exc:  # noqa: BLE001
                await websocket.send_json({"type": "error", "message": str(exc)})

    async def receiver() -> None:
        while True:
            msg = await websocket.receive_json()
            mtype = msg.get("type")
            if mtype == "confirm_response":
                fut = pending.get(msg.get("id"))
                if fut is not None and not fut.done():
                    fut.set_result(msg.get("choice", "deny"))
            elif mtype == "ask_response":
                fut = pending_ask.get(msg.get("id"))
                if fut is not None and not fut.done():
                    fut.set_result(msg.get("answer", ""))
            elif mtype == "skill_instruction":
                await user_queue.put(msg)

    try:
        await asyncio.gather(runner(), receiver())
    except WebSocketDisconnect:
        pass
