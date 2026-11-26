"""模型组相关数据模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ModelConfig(BaseModel):
    """单个模型的接入配置。

    属性:
        base_url: OpenAI 兼容端点地址。
        api_key: API 密钥；前端提交时为明文，服务层存库前加密，读回时置空（留空=不修改）。
        model: 模型名称。
    """

    base_url: str = ""
    api_key: str = ""
    model: str = ""


class ModelGroup(BaseModel):
    """模型组：vlm / 快速 / pro 三个模型，各自独立配置。

    属性:
        id: 唯一标识。
        name: 名称。
        enabled: 是否启用（应用层保证同时仅一个启用）。
        vlm: 视觉模型配置。
        fast: 快速模型配置。
        pro: 主力模型配置。
    """

    id: str = ""
    name: str = ""
    enabled: bool = False
    vlm: ModelConfig = Field(default_factory=ModelConfig)
    fast: ModelConfig = Field(default_factory=ModelConfig)
    pro: ModelConfig = Field(default_factory=ModelConfig)
