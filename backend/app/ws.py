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
from backend.agent.llm import LLMClient
from backend.agent.context import ContextAssembler
from backend.agent.delegator import DelegateTool
from backend.agent.events import EventSink
from backend.agent.memory_analyzer import MemoryAnalyzer
from backend.agent.model_router import ModelRouter
from backend.agent.profile_analyzer import ProfileAnalyzer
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

    # 时间线事件汇聚点：主 loop 与 sub agent 共用，统一向前端广播
    sink = EventSink(websocket.send_json)

    lead_service = LeadAgentService()
    skill_service = SkillService()
    session_service = SessionService()
    model_router = ModelRouter(ModelGroupService())
    memory_analyzer = MemoryAnalyzer(model_router, lead_service)
    profile_analyzer = ProfileAnalyzer(model_router, lead_service)
    semaphore = asyncio.Semaphore(_SUB_AGENT_LIMIT)

    async def gen_session_title(session_id: str, user_message: str) -> None:
        """首次对话结束后，用 fast 模型生成简洁的会话标题（失败静默）。"""
        try:
            base_url, api_key, model = model_router.resolve("fast")
            llm = LLMClient(base_url, api_key)
            messages = [
                {"role": "system", "content": "你是会话标题生成器。根据用户的第一条请求，生成一个简洁的会话标题（不超过 20 个字）。只输出标题文本，不要输出其他内容。"},
                {"role": "user", "content": user_message},
            ]
            resp = await llm.chat(model, messages)
            title = resp["content"].strip().strip('"').strip("'")[:30]
            if title:
                session_service.set_title(session_id, title)
                # 实时通知前端更新标题（顶部栏与会话列表）
                await sink.send({"type": "session_title", "session_id": session_id, "title": title})
        except Exception:  # noqa: BLE001 - 标题生成失败静默
            pass

    # 完整对话（含工具轨迹），即短期记忆，发给 LLM
    conversation: list[dict] = []
    # 待确认/待反问的 future
    pending: dict[str, asyncio.Future] = {}
    pending_ask: dict[str, asyncio.Future] = {}
    # 会话级权限状态（跨轮持久）
    auto_authorize = False  # 自动授权开关：开启后所有确认默认通过
    session_allowed: set[tuple[str, str]] = set()  # 本会话已允许的高风险 (tool, operation)
    session_dirs: set[str] = set()  # 本会话临时授权的目录
    # 用户消息队列
    user_queue: asyncio.Queue = asyncio.Queue()

    async def gen_confirm_text(action_desc: str) -> tuple[str, str]:
        """用 fast 模型为高风险动作生成友好的标题与目的描述。"""
        try:
            base_url, api_key, model = model_router.resolve("fast")
            llm = LLMClient(base_url, api_key)
            recent_user = ""
            for m in reversed(conversation):
                if m.get("role") == "user":
                    recent_user = m["content"]
                    break
            messages = [
                {
                    "role": "system",
                    "content": (
                        "你是确认弹窗文案生成器。根据用户最近的请求和即将执行的动作，生成一个简洁的确认标题"
                        "（如「执行 Python 代码」）和一句说明目的的描述（说明这次动作为了完成什么）。"
                        "只输出 JSON：{\"title\": \"...\", \"description\": \"...\"}。不要输出 JSON 以外的内容。"
                    ),
                },
                {"role": "user", "content": f"用户请求：{recent_user}\n即将执行的动作：{action_desc}"},
            ]
            resp = await llm.chat(model, messages)
            text = resp["content"].strip()
            text = text.strip("```").strip()
            import json as _json
            import re as _re
            m = _re.search(r"\{.*\}", text, _re.DOTALL)
            data = _json.loads(m.group(0)) if m else {}
            title = data.get("title") if isinstance(data, dict) else ""
            desc = data.get("description") if isinstance(data, dict) else ""
            return (title or "高风险操作确认"), (desc or action_desc)
        except Exception:  # noqa: BLE001 - 生成失败回退默认文案
            return "高风险操作确认", action_desc

    async def confirm(kind: str, description: str, options: list[str], detail: dict | None = None) -> str:
        """确认回调：发 confirm_request，挂起等待 confirm_response；自动授权时直接允许。"""
        if auto_authorize:
            # 路径越界时自动授权按「永久允许」处理：把所在目录加入授权目录并持久化，
            # 避免后续每次访问同一目录都重复触发越界确认
            if kind == "path_outside" and "allow_permanent" in options:
                return "allow_permanent"
            return "allow_once"
        title = "路径越界确认" if kind == "path_outside" else "高风险操作确认"
        desc = description
        if kind == "high_risk":
            title, desc = await gen_confirm_text(description)
        cid = uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        pending[cid] = fut
        await websocket.send_json({
            "type": "confirm_request", "id": cid, "kind": kind,
            "title": title, "description": desc, "options": options,
            "detail": detail or {},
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
                skill_service=skill_service, sink=sink,
            )
            registry = build_basic_tools(agent.workspace, _venv_manager)
            registry.add(SearchTool())
            registry.add(DelegateTool(factory, agent.workspace, agent.authorized_dirs, semaphore))
            registry.add(AskTool(ask))
            registry.add(UpdateMemoryTool(lead_service, agent.id))
            executor = ToolExecutor(
                registry, agent.workspace, agent.authorized_dirs, confirm, persist_dir,
                session_allowed=session_allowed, session_dirs=session_dirs,
            )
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
                await sink.send({"type": "token", "content": token})

            try:
                await loop.run(lead_system, conversation, on_token, on_event=sink.send)
                final = "".join(reply_parts)
                conversation.append({"role": "assistant", "content": final})
                # 会话落盘
                if current_session_id:
                    session = session_service.get(current_session_id)
                    first_time = session is not None and (not session.title or session.title == "新会话")
                    title = content[:20] if first_time else None
                    session_service.save_messages(current_session_id, conversation, title=title)
                    # 首次对话结束后，用模型生成标题（异步覆盖临时标题）
                    if first_time:
                        asyncio.create_task(gen_session_title(current_session_id, content))
                # 后台异步记忆 + 画像分析（不阻塞主循环）
                asyncio.create_task(memory_analyzer.analyze_and_update(agent.id, content, final))
                asyncio.create_task(profile_analyzer.analyze_and_update(agent.id, content, final))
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
            elif mtype == "auto_authorize":
                nonlocal auto_authorize
                auto_authorize = bool(msg.get("value", False))
            elif mtype == "user_message":
                await user_queue.put(msg)

    try:
        await asyncio.gather(agent_runner(), receiver())
    except WebSocketDisconnect:
        pass
