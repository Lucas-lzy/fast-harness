"""自然语言构建 skill：根据名称+作用生成 markdown 格式的 skill 指令。"""

from __future__ import annotations

from backend.agent.llm import LLMClient
from backend.agent.model_router import ModelRouter

_SYSTEM_PROMPT = (
    "你是 skill 构建器。根据技能名称和技能作用，生成一份 markdown 格式的 skill 指令文档，"
    "供 skill agent 阅读执行。文档需包含：技能目标、执行步骤、可用工具、输入输出格式。"
    "只输出 markdown 内容，不要输出任何解释。"
)


class SkillBuilder:
    """根据名称+作用生成 skill 指令（md）。"""

    def __init__(self, model_router: ModelRouter) -> None:
        """初始化构建器。

        参数:
            model_router: 模型路由（用 pro 模型）。
        """
        self._model_router = model_router

    async def generate_instructions(self, name: str, description: str) -> str:
        """生成 md 格式的 skill 指令。

        参数:
            name: 技能名称。
            description: 技能作用。

        返回:
            markdown 指令内容。
        """
        base_url, api_key, model = self._model_router.resolve("pro")
        llm = LLMClient(base_url, api_key)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"技能名称：{name}\n技能作用：{description}"},
        ]
        resp = await llm.chat(model, messages)
        return resp["content"].strip()
