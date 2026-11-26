"""自然语言构建 skill：根据用户描述生成 skill（名称/描述/指令）。"""

from __future__ import annotations

import json
import re

from backend.agent.llm import LLMClient
from backend.agent.model_router import ModelRouter
from backend.models.skill import Skill

_SYSTEM_PROMPT = (
    "你是 skill 构建器。根据用户描述，生成一个可复用的 skill。"
    "只输出 JSON：{\"name\": \"简短英文名\", \"description\": \"供命中判断的一句话描述\", "
    "\"instructions\": \"完整指令，告诉 skill agent 如何完成任务\"}。"
    "不要输出 JSON 以外的内容。"
)


class SkillBuilder:
    """根据自然语言描述生成 skill。"""

    def __init__(self, model_router: ModelRouter) -> None:
        """初始化构建器。

        参数:
            model_router: 模型路由（用 pro 模型）。
        """
        self._model_router = model_router

    async def generate(self, description: str) -> Skill:
        """根据描述生成 skill（草稿，未入库）。"""
        base_url, api_key, model = self._model_router.resolve("pro")
        llm = LLMClient(base_url, api_key)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": description},
        ]
        resp = await llm.chat(model, messages)
        data = self._parse_json(resp["content"])
        return Skill(
            name=data.get("name", ""),
            description=data.get("description", ""),
            instructions=data.get("instructions", ""),
        )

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
