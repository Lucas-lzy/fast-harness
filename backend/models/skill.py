"""Skill 数据模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Skill(BaseModel):
    """Skill 实体。

    属性:
        id: 唯一标识。
        name: 名称。
        description: 描述（供 lead 判断命中用）。
        instructions: 完整指令（命中后注入 skill agent）。
        params: 参数/输入定义。
        author: 作者。
        version: 版本。
        scripts_dir: 脚本目录（文件系统）。
        authorized_lead_agent_ids: 授权使用的 lead agent id 列表；空 = 默认授权全部。
        enabled: 是否启用。
    """

    id: str = ""
    name: str = ""
    description: str = ""
    instructions: str = ""
    params: dict = Field(default_factory=dict)
    author: str = ""
    version: str = ""
    scripts_dir: str = ""
    authorized_lead_agent_ids: list[str] = Field(default_factory=list)
    enabled: bool = True
