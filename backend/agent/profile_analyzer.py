"""后台画像分析：每轮对话后，用 fast 模型提取用户画像字段并更新 PROFILE.md。"""

from __future__ import annotations

import json
import re

from backend.agent.llm import LLMClient
from backend.agent.model_router import ModelRouter
from backend.app.services.lead_agent_service import PROFILE_FIELDS, LeadAgentService

_SYSTEM_PROMPT = (
    "你是用户画像分析器。从用户消息中提取用户的稳定画像信息，只提取明确提到、有把握的字段。"
    f"可选字段：{'、'.join(PROFILE_FIELDS)}。"
    "只输出 JSON 对象，键为字段名，值为提取到的内容（字符串）。没有可提取的就输出 {}。"
    "不要输出 JSON 以外的内容。"
)


class ProfileAnalyzer:
    """后台异步分析对话并更新用户画像（固定字段，只更新不累加）。"""

    def __init__(self, model_router: ModelRouter, lead_service: LeadAgentService) -> None:
        """初始化画像分析器。

        参数:
            model_router: 模型路由（用 fast 模型）。
            lead_service: lead agent 服务。
        """
        self._model_router = model_router
        self._lead_service = lead_service

    async def analyze_and_update(self, lead_agent_id: str, user_message: str, assistant_reply: str) -> None:
        """分析一轮对话并更新画像字段（失败静默）。"""
        try:
            fields = await self._analyze(user_message, assistant_reply)
        except Exception:  # noqa: BLE001 - 后台分析失败静默
            return
        if fields:
            self._lead_service.update_profile(lead_agent_id, fields)

    async def _analyze(self, user_message: str, assistant_reply: str) -> dict:
        """调用 fast 模型提取画像字段，返回字段名 -> 值。"""
        base_url, api_key, model = self._model_router.resolve("fast")
        llm = LLMClient(base_url, api_key)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"用户消息：{user_message}\n助手回复：{assistant_reply}"},
        ]
        resp = await llm.chat(model, messages)
        return self._parse_json(resp["content"])

    @staticmethod
    def _parse_json(text: str) -> dict:
        """从模型输出中稳健提取 JSON 对象。"""
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", text, re.DOTALL)
            if not m:
                return {}
            try:
                data = json.loads(m.group(0))
            except json.JSONDecodeError:
                return {}
        return data if isinstance(data, dict) else {}
