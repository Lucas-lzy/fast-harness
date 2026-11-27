"""sub agent：独立上下文执行任务，返回结果文本。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from backend.agent.agent_loop import AgentLoop
from backend.agent.context import ContextAssembler
from backend.agent.events import EventSink
from backend.agent.model_router import ModelRouter
from backend.agent.skill_agent import SkillAgent
from backend.agent.tool_executor import ConfirmCallback, ToolExecutor
from backend.app.services.skill_service import SkillService
from backend.tools import build_basic_tools
from backend.tools.browser_tool import BrowserTool
from backend.tools.playwright_manager import PlaywrightManager
from backend.tools.registry import ToolRegistry
from backend.tools.venv_manager import DynamicVenvManager

# 持久化授权目录的回调
PersistDirCallback = Callable[[str], Awaitable[None]]


class SubAgent:
    """通用 sub agent（code / general）：用指定工具集，独立上下文执行单个任务。"""

    def __init__(
        self,
        agent_type: str,
        workspace: str,
        authorized_dirs: list[str],
        model_router: ModelRouter,
        confirm: ConfirmCallback,
        persist_dir: PersistDirCallback | None,
        registry: ToolRegistry,
        tier: str = "pro",
        sink: EventSink | None = None,
    ) -> None:
        """初始化 sub agent。

        参数:
            agent_type: 类型（code/general）。
            workspace: 工作空间。
            authorized_dirs: 授权目录。
            model_router: 模型路由。
            confirm: 确认回调。
            persist_dir: 永久授权回调。
            registry: 该 sub agent 的工具集。
            tier: 模型档位。
            sink: 时间线事件汇聚点（向前端上抛内部轮次）。
        """
        self._system = ContextAssembler.build_sub_system(agent_type, workspace, authorized_dirs)
        self._model_router = model_router
        self._tier = tier
        self._executor = ToolExecutor(registry, workspace, authorized_dirs, confirm, persist_dir)
        self._sink = sink

    async def run(self, task: str, materials: str = "") -> str:
        """执行任务，返回最终结果文本。"""
        user_content = f"任务：{task}"
        if materials:
            user_content += f"\n\n相关材料：\n{materials}"
        conversation = [{"role": "user", "content": user_content}]
        parts: list[str] = []

        async def on_token(token: str) -> None:
            parts.append(token)
            if self._sink:
                await self._sink.send({"type": "token", "content": token})

        loop = AgentLoop(self._model_router, self._executor, self._tier)
        await loop.run(self._system, conversation, on_token, on_event=self._sink.send if self._sink else None)
        return "".join(parts)


class BrowserSubAgent:
    """浏览器 sub agent：每次运行新建浏览器实例，用完保存登录态并销毁。"""

    def __init__(
        self,
        workspace: str,
        authorized_dirs: list[str],
        model_router: ModelRouter,
        confirm: ConfirmCallback,
        persist_dir: PersistDirCallback | None,
        storage_state_path: str | None,
        headless: bool = True,
        sink: EventSink | None = None,
    ) -> None:
        """初始化浏览器 sub agent。

        参数:
            workspace: 工作空间。
            authorized_dirs: 授权目录。
            model_router: 模型路由。
            confirm: 确认回调。
            persist_dir: 永久授权回调。
            storage_state_path: 登录态持久化文件路径。
            headless: 是否无头运行。
            sink: 时间线事件汇聚点。
        """
        self._workspace = workspace
        self._authorized_dirs = authorized_dirs
        self._model_router = model_router
        self._confirm = confirm
        self._persist_dir = persist_dir
        self._storage_state_path = storage_state_path
        self._headless = headless
        self._sink = sink

    async def run(self, task: str, materials: str = "") -> str:
        """执行浏览器任务，返回最终结果文本。"""
        manager = PlaywrightManager(headless=self._headless, storage_state_path=self._storage_state_path)
        registry = ToolRegistry([BrowserTool(manager)])
        executor = ToolExecutor(registry, self._workspace, self._authorized_dirs, self._confirm, self._persist_dir)
        system = ContextAssembler.build_sub_system("browser", self._workspace, self._authorized_dirs)

        user_content = f"任务：{task}"
        if materials:
            user_content += f"\n\n相关材料：\n{materials}"
        conversation = [{"role": "user", "content": user_content}]
        parts: list[str] = []

        async def on_token(token: str) -> None:
            parts.append(token)
            if self._sink:
                await self._sink.send({"type": "token", "content": token})

        loop = AgentLoop(self._model_router, executor, "pro")
        try:
            await loop.run(system, conversation, on_token, on_event=self._sink.send if self._sink else None)
            return "".join(parts)
        finally:
            await manager.save_auth()
            await manager.close()


class _StubSubAgent:
    """未实现的 sub agent 类型，返回明确提示。"""

    def __init__(self, agent_type: str) -> None:
        self._agent_type = agent_type

    async def run(self, task: str, materials: str = "") -> str:
        return f"sub agent 类型「{self._agent_type}」尚未实现（将在后续里程碑支持）。"


class SubAgentFactory:
    """按类型创建 sub agent。"""

    def __init__(
        self,
        model_router: ModelRouter,
        venv_manager: DynamicVenvManager,
        confirm: ConfirmCallback,
        persist_dir: PersistDirCallback | None,
        browser_storage_path: str | None = None,
        browser_headless: bool = True,
        mcp_tools: list | None = None,
        skill_service: SkillService | None = None,
        sink: EventSink | None = None,
    ) -> None:
        """初始化工厂。

        参数:
            model_router: 模型路由。
            venv_manager: 动态 venv 管理器。
            confirm: 确认回调。
            persist_dir: 永久授权回调。
            browser_storage_path: 浏览器登录态路径。
            browser_headless: 浏览器是否无头。
            mcp_tools: 注入通用 agent 的 MCP 工具列表。
            skill_service: skill 服务（用于 skill agent）。
            sink: 时间线事件汇聚点（透传给 sub agent）。
        """
        self._model_router = model_router
        self._venv_manager = venv_manager
        self._confirm = confirm
        self._persist_dir = persist_dir
        self._browser_storage_path = browser_storage_path
        self._browser_headless = browser_headless
        self._mcp_tools = mcp_tools or []
        self._skill_service = skill_service
        self._sink = sink

    def create(self, agent_type: str, workspace: str, authorized_dirs: list[str], skill: str | None = None):
        """创建 sub agent；未实现的类型返回 stub。"""
        if agent_type == "browser":
            return BrowserSubAgent(
                workspace, authorized_dirs, self._model_router, self._confirm,
                self._persist_dir, self._browser_storage_path, self._browser_headless,
                sink=self._sink,
            )
        if agent_type == "skill":
            if self._skill_service is None or skill is None:
                return _StubSubAgent("skill")
            skill_obj = self._skill_service.get_by_name(skill)
            if skill_obj is None:
                return _StubSubAgent("skill")
            return SkillAgent(
                skill_obj, workspace, authorized_dirs, self._model_router,
                self._confirm, self._persist_dir, self._venv_manager,
                sink=self._sink,
            )
        if agent_type in ("code", "general"):
            registry = build_basic_tools(workspace, self._venv_manager)
            if agent_type == "general":
                # 通用 agent 注入 MCP 工具
                for t in self._mcp_tools:
                    registry.add(t)
            return SubAgent(
                agent_type, workspace, authorized_dirs, self._model_router,
                self._confirm, self._persist_dir, registry,
                sink=self._sink,
            )
        return _StubSubAgent(agent_type)
