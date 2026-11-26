"""委派工具：lead 委派 sub agent 完成任务。"""

from __future__ import annotations

import asyncio

from backend.agent.sub_agent import SubAgentFactory
from backend.tools.base import Tool


class DelegateTool(Tool):
    """委派一个 sub agent 独立完成任务，返回其结果；可并行委派多个。"""

    name = "delegate"
    description = "委派一个 sub agent 独立完成任务，返回其结果。任务较多时可同时调用多个以并行执行。"
    parameters = {
        "type": "object",
        "properties": {
            "sub_agent": {
                "type": "string",
                "enum": ["code", "general", "skill", "browser", "loop"],
                "description": "sub agent 类型：code=编码任务，general=通用任务",
            },
            "task": {"type": "string", "description": "任务描述（要清晰、自包含）"},
            "materials": {"type": "string", "description": "相关材料/上下文（可选）"},
            "skill": {"type": "string", "description": "skill 名称（sub_agent=skill 时必填）"},
        },
        "required": ["sub_agent", "task"],
    }

    def __init__(
        self,
        factory: SubAgentFactory,
        workspace: str,
        authorized_dirs: list[str],
        semaphore: asyncio.Semaphore,
    ) -> None:
        """初始化委派工具。

        参数:
            factory: sub agent 工厂。
            workspace: 工作空间。
            authorized_dirs: 授权目录。
            semaphore: 全局并发上限信号量。
        """
        self._factory = factory
        self._workspace = workspace
        self._authorized_dirs = authorized_dirs
        self._semaphore = semaphore

    async def execute(self, sub_agent: str, task: str, materials: str = "", skill: str | None = None) -> str:
        """创建 sub agent 并执行任务，返回结果。"""
        async with self._semaphore:  # 受全局并发上限约束
            sub = self._factory.create(sub_agent, self._workspace, self._authorized_dirs, skill=skill)
            return await sub.run(task, materials)
