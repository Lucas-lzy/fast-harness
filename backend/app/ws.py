"""WebSocket 对话路由（含工具调用、高风险确认、委派、反问）。

事件协议：
- 客户端→后端：user_message / confirm_response / ask_response
- 后端→客户端：token / tool_call / confirm_request / ask_request / error / done
"""

from __future__ import annotations

import asyncio
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.agent.agent_loop import AgentLoop
from backend.agent.ask_tool import AskTool
from backend.agent.context import ContextAssembler
from backend.agent.delegator import DelegateTool
from backend.agent.memory_analyzer import MemoryAnalyzer
from backend.agent.model_router import ModelRouter
from backend.agent.sub_agent import SubAgentFactory
from backend.agent.tool_executor import ToolExecutor
from backend.agent.update_memory_tool import UpdateMemoryTool
from backend.app.services.lead_agent_service import LeadAgentService
from backend.app.services.session_service import SessionService
from backend.app.services.model_group_service import ModelGroupService
from backend.app.services.skill_service import SkillService
from backend.infra.storage import default_data_dir
from backend.tools import build_basic_tools
from backend.tools.search_tool import SearchTool
from backend.tools.venv_manager import DynamicVenvManager

router = APIRouter()

# 共享的动态 venv 管理器（模板 venv 全局一份）
_venv_manager = DynamicVenvManager()
# 全局 sub agent 并发上限（可配置，默认 10）
_SUB_AGENT_LIMIT = 10


@router.websocket("/ws/chat")
async def ws_chat(websocket: WebSocket) -> None:
    """处理一次对话连接：顺序跑 lead agent loop，支持确认/反问/委派。"""
    await websocket.accept()

    lead_service = LeadAgentService()
    skill_service = SkillService()
    session_service = SessionService()
    model_router = ModelRouter(ModelGroupService())
    memory_analyzer = MemoryAnalyzer(model_router, lead_service)
    semaphore = asyncio.Semaphore(_SUB_AGENT_LIMIT)

    # 完整对话（含工具轨迹），即短期记忆，发给 LLM
    conversation: list[dict] = []
    # 待确认/待反问的 future
    pending: dict[str, asyncio.Future] = {}
    pending_ask: dict[str, asyncio.Future] = {}
    # 用户消息队列
    user_queue: asyncio.Queue = asyncio.Queue()

    async def confirm(kind: str, description: str, options: list[str]) -> str:
        """确认回调：发 confirm_request，挂起等待 confirm_response。"""
        cid = uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        pending[cid] = fut
        await websocket.send_json({
            "type": "confirm_request", "id": cid, "kind": kind,
            "description": description, "options": options,
        })
        try:
            return await fut
        finally:
            pending.pop(cid, None)

    async def ask(question: str, options: list[str], recommendation: str) -> str:
        """反问回调：发 ask_request，挂起等待 ask_response。"""
        cid = uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        pending_ask[cid] = fut
        await websocket.send_json({
            "type": "ask_request", "id": cid, "question": question,
            "options": options, "recommendation": recommendation,
        })
        try:
            return await fut
        finally:
            pending_ask.pop(cid, None)

    async def agent_runner() -> None:
        """顺序处理用户消息，跑 lead agent loop，并持久化会话。"""
        current_session_id: str | None = None
        while True:
            msg = await user_queue.get()
            agent_id = msg.get("lead_agent_id", "")
            content = msg.get("content", "")
            session_id = msg.get("session_id", "")
            agent = lead_service.get(agent_id)
            if agent is None:
                await websocket.send_json({"type": "error", "message": "lead agent 不存在"})
                continue

            async def persist_dir(path: str) -> None:
                """「永久允许」：把路径加入 lead agent 授权目录并持久化。"""
                if path not in agent.authorized_dirs:
                    agent.authorized_dirs.append(path)
                    lead_service.update(agent.id, agent)

            # 构建 lead 工具集：基础工具 + 委派 + 反问
            browser_storage = str(default_data_dir() / "browser" / agent.id / "storage_state.json")
            factory = SubAgentFactory(
                model_router, _venv_manager, confirm, persist_dir, browser_storage,
                skill_service=skill_service,
            )
            registry = build_basic_tools(agent.workspace, _venv_manager)
            registry.add(SearchTool())
            registry.add(DelegateTool(factory, agent.workspace, agent.authorized_dirs, semaphore))
            registry.add(AskTool(ask))
            registry.add(UpdateMemoryTool(lead_service, agent.id))
            executor = ToolExecutor(registry, agent.workspace, agent.authorized_dirs, confirm, persist_dir)
            loop = AgentLoop(model_router, executor, "pro")
            skills = skill_service.list_for_lead(agent.id)
            lead_system = ContextAssembler.build_lead_system(
                agent, [{"name": s.name, "description": s.description} for s in skills],
            )

            # 会话加载/切换
            if session_id and session_id != current_session_id:
                session = session_service.get(session_id)
                conversation[:] = list(session.messages) if session is not None else []
                current_session_id = session_id
            elif not session_id:
                current_session_id = None

            conversation.append({"role": "user", "content": content})
            reply_parts: list[str] = []

            async def on_token(token: str) -> None:
                reply_parts.append(token)
                await websocket.send_json({"type": "token", "content": token})

            async def on_tool_call(name: str, args: dict) -> None:
                await websocket.send_json({"type": "tool_call", "name": name, "args": args})

            try:
                await loop.run(lead_system, conversation, on_token, on_tool_call)
                final = "".join(reply_parts)
                conversation.append({"role": "assistant", "content": final})
                # 会话落盘
                if current_session_id:
                    session = session_service.get(current_session_id)
                    title = None
                    if session is not None and (not session.title or session.title == "新会话"):
                        title = content[:20]
                    session_service.save_messages(current_session_id, conversation, title=title)
                # 后台异步记忆分析（不阻塞主循环）
                asyncio.create_task(memory_analyzer.analyze_and_update(agent.id, content, final))
                await websocket.send_json({"type": "done"})
            except Exception as exc:  # noqa: BLE001 - 回传错误给前端
                await websocket.send_json({"type": "error", "message": str(exc)})

    async def receiver() -> None:
        """接收消息：user_message 入队，confirm/ask 响应解决 future。"""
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
            elif mtype == "user_message":
                await user_queue.put(msg)

    try:
        await asyncio.gather(agent_runner(), receiver())
    except WebSocketDisconnect:
        pass
