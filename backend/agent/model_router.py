"""模型路由：按档位从启用模型组解析模型配置。"""

from __future__ import annotations

from backend.app.services.model_group_service import ModelGroupService


class ModelRouter:
    """按档位（pro / fast / vlm）从「启用的模型组」解析 (base_url, api_key, model)。"""

    def __init__(self, service: ModelGroupService) -> None:
        """初始化路由。

        参数:
            service: 模型组服务，用于取启用组（解密后）。
        """
        self._service = service

    def resolve(self, tier: str) -> tuple[str, str, str]:
        """解析指定档位的模型配置。

        参数:
            tier: 档位，取值 pro / fast / vlm。

        返回:
            (base_url, api_key, model) 三元组。

        异常:
            RuntimeError: 未启用模型组，或该档位未配置模型。
        """
        group = self._service.get_enabled_decrypted()
        if group is None:
            raise RuntimeError("未启用任何模型组")
        cfg = getattr(group, tier, None)
        if cfg is None or not cfg.model:
            raise RuntimeError(f"启用模型组未配置 {tier} 模型")
        return cfg.base_url, cfg.api_key, cfg.model
