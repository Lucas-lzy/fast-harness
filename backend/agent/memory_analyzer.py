"""后台记忆分析：每轮对话后，用 fast 模型提取值得记住的信息并追加到 MEMORY.md。"""

from __future__ import annotations

import json
import re

from backend.agent.llm import LLMClient
from backend.agent.model_router import ModelRouter
from backend.app.services.lead_agent_service import LeadAgentService

_SYSTEM_PROMPT = (
    "你是记忆分析器。从用户消息中提取值得长期记住的信息（偏好、事实、决策等）。"
    "只输出 JSON：{\"memory\": [\"条目1\", \"条目2\"]}。没有值得记住的就输出 {\"memory\": []}。"
    "不要输出 JSON 以外的内容。"
)


class MemoryAnalyzer:
    """后台异步分析对话并追加长期记忆（不阻塞主对话循环）。"""

    def __init__(self, model_router: ModelRouter, lead_service: LeadAgentService) -> None:
        """初始化分析器。

        参数:
            model_router: 模型路由（用 fast 模型）。
            lead_service: lead agent 服务。
        """
        self._model_router = model_router
        self._lead_service = lead_service

    async def analyze_and_update(self, lead_agent_id: str, user_message: str, assistant_reply: str) -> None:
        """分析一轮对话并追加记忆（失败静默）。"""
        try:
            items = await self._analyze(user_message, assistant_reply)
        except Exception:  # noqa: BLE001 - 后台分析失败静默
            return
        for item in items:
            if item.strip():
                self._lead_service.append_memory(lead_agent_id, f"- {item.strip()}")

    async def _analyze(self, user_message: str, assistant_reply: str) -> list[str]:
        """调用 fast 模型分析，返回记忆条目列表。"""
        base_url, api_key, model = self._model_router.resolve("fast")
        llm = LLMClient(base_url, api_key)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"用户消息：{user_message}\n助手回复：{assistant_reply}"},
        ]
        resp = await llm.chat(model, messages)
        data = self._parse_json(resp["content"])
        return data.get("memory", [])

    @staticmethod
    def _parse_json(text: str) -> dict:
        """从模型输出中稳健提取 JSON。"""
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", text, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(0))
                except json.JSONDecodeError:
                    pass
        return {}
