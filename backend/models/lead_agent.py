"""Lead agent 数据模型。

数据库只存结构化字段；系统提示词、画像、用户画像、长期记忆分别存为
AGENT.md / SOUL.md / PROFILE.md / MEMORY.md 文件（见 lead_agent_service）。
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class LeadAgent(BaseModel):
    """Lead agent 实体。

    属性:
        id: 唯一标识。
        name: 名称。
        description: 一句话描述。
        workspace: 工作空间目录（临时文件、python 脚本等）。
        authorized_dirs: 授权目录列表（agent 可访问的本机目录）。
        model_group_id: 关联的模型组。
        enabled_skill_ids: 授权使用的 skill 列表。
        authorized_mcp_tools: 授权使用的 MCP 工具名列表。
        agent_md: AGENT.md 内容（系统提示词）。
        soul_md: SOUL.md 内容（lead 画像）。
        profile_md: PROFILE.md 内容（用户画像）。
        memory_md: MEMORY.md 内容（长期记忆）。
    """

    id: str = ""
    name: str = ""
    description: str = ""
    workspace: str = ""
    authorized_dirs: list[str] = Field(default_factory=list)
    model_group_id: str = ""
    enabled_skill_ids: list[str] = Field(default_factory=list)
    authorized_mcp_tools: list[str] = Field(default_factory=list)
    is_builtin: bool = False
    # 配置文件内容（读写文件，不入库）
    agent_md: str = ""
    soul_md: str = ""
    profile_md: str = ""
    memory_md: str = ""
    updated_at: str = ""
