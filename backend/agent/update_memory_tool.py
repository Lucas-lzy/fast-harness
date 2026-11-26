"""更新记忆工具：lead agent 专属，追加一条长期记忆到 MEMORY.md。"""

from __future__ import annotations

from backend.app.services.lead_agent_service import LeadAgentService
from backend.tools.base import Tool


class UpdateMemoryTool(Tool):
    """记住一条长期记忆（追加到 MEMORY.md）。"""

    name = "remember"
    description = "记住一条值得长期记住的信息（追加到长期记忆）。"
    parameters = {
        "type": "object",
        "properties": {
            "content": {"type": "string", "description": "要记住的内容"},
        },
        "required": ["content"],
    }

    def __init__(self, lead_service: LeadAgentService, lead_agent_id: str) -> None:
        """初始化工具。

        参数:
            lead_service: lead agent 服务。
            lead_agent_id: 关联的 lead agent id。
        """
        self._lead_service = lead_service
        self._agent_id = lead_agent_id

    async def execute(self, content: str) -> str:
        """追加记忆。"""
        self._lead_service.append_memory(self._agent_id, f"- {content.strip()}")
        return "已记住"
