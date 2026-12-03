"""会话（session）数据模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Session(BaseModel):
    """会话实体：承载与某个 lead agent 的一段对话。

    属性:
        id: 唯一标识。
        lead_agent_id: 关联的 lead agent。
        title: 会话标题。
        messages: 短期记忆，仅记每轮输入/输出（[{role, content}]）。
        status: 状态（active / closed）。
    """

    id: str = ""
    lead_agent_id: str = ""
    title: str = ""
    messages: list[dict] = Field(default_factory=list)
    status: str = "active"
    updated_at: str = ""
