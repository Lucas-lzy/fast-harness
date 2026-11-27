"""skill agent：命中 skill 后，加载其指令并执行。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from backend.agent.agent_loop import AgentLoop
from backend.agent.events import EventSink
from backend.agent.model_router import ModelRouter
from backend.agent.tool_executor import ConfirmCallback, ToolExecutor
from backend.models.skill import Skill
from backend.tools import build_basic_tools
from backend.tools.venv_manager import DynamicVenvManager

PersistDirCallback = Callable[[str], Awaitable[None]]


class SkillAgent:
    """执行单个 skill：以 skill 指令为系统提示词，用基础工具（可跑脚本）完成任务。"""

    def __init__(
        self,
        skill: Skill,
        workspace: str,
        authorized_dirs: list[str],
        model_router: ModelRouter,
        confirm: ConfirmCallback,
        persist_dir: PersistDirCallback | None,
        venv_manager: DynamicVenvManager,
        sink: EventSink | None = None,
    ) -> None:
        """初始化 skill agent。

        参数:
            skill: 命中的 skill。
            workspace: 工作空间。
            authorized_dirs: 授权目录。
            model_router: 模型路由。
            confirm: 确认回调。
            persist_dir: 永久授权回调。
            venv_manager: 动态 venv 管理器。
            sink: 时间线事件汇聚点。
        """
        env_lines = [f"工作空间：{workspace}"]
        if authorized_dirs:
            env_lines.append("授权目录：" + "；".join(authorized_dirs))
        self._system = f"{skill.instructions}\n\n" + "\n".join(env_lines)
        self._model_router = model_router
        registry = build_basic_tools(workspace, venv_manager)
        self._executor = ToolExecutor(registry, workspace, authorized_dirs, confirm, persist_dir)
        self._sink = sink

    async def run(self, task: str, materials: str = "") -> str:
        """执行 skill 任务，返回结果文本。"""
        user_content = f"任务：{task}"
        if materials:
            user_content += f"\n\n相关材料：\n{materials}"
        conversation = [{"role": "user", "content": user_content}]
        parts: list[str] = []

        async def on_token(token: str) -> None:
            parts.append(token)
            if self._sink:
                await self._sink.send({"type": "token", "content": token})

        loop = AgentLoop(self._model_router, self._executor, "pro")
        await loop.run(self._system, conversation, on_token, on_event=self._sink.send if self._sink else None)
        return "".join(parts)
