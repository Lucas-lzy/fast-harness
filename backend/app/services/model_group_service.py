"""模型组服务：CRUD、启用切换、api_key 加解密。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from backend.infra.storage import Storage
from backend.models.model_group import ModelConfig, ModelGroup
from backend.security import crypto


def _now() -> str:
    """返回当前 UTC 时间的 ISO 字符串。"""
    return datetime.now(timezone.utc).isoformat()


class ModelGroupService:
    """模型组的业务逻辑。

    职责：
    - CRUD 与启用切换（同时仅一个启用）。
    - api_key 存前加密、读时脱敏；内部用 get_enabled_decrypted() 取解密配置。
    """

    # 三个模型档位
    _TIERS = ("vlm", "fast", "pro")

    def __init__(self, storage: Storage | None = None) -> None:
        """初始化服务。

        参数:
            storage: 存储实例；缺省时新建默认 Storage。
        """
        self.storage = storage or Storage()

    # ---- 内部转换 ----

    def _serialize_models(self, group: ModelGroup) -> str:
        """把 vlm/fast/pro 序列化为 JSON；api_key 非空则加密后存。"""
        data: dict = {}
        for tier in self._TIERS:
            cfg: ModelConfig = getattr(group, tier)
            key = crypto.encrypt(cfg.api_key) if cfg.api_key else ""
            data[tier] = {"base_url": cfg.base_url, "api_key": key, "model": cfg.model}
        return json.dumps(data, ensure_ascii=False)

    def _row_to_group(self, row, decrypt: bool) -> ModelGroup:
        """数据库行转 ModelGroup。

        参数:
            row: sqlite3.Row。
            decrypt: 为 True 时解密 api_key（仅内部使用）；为 False 时 api_key 置空（对外脱敏）。
        """
        models = json.loads(row["models"])

        def build(tier: str) -> ModelConfig:
            m = models.get(tier, {})
            key = m.get("api_key", "")
            if decrypt and key:
                key = crypto.decrypt(key)
            elif not decrypt:
                key = ""
            return ModelConfig(
                base_url=m.get("base_url", ""),
                api_key=key,
                model=m.get("model", ""),
            )

        return ModelGroup(
            id=row["id"],
            name=row["name"],
            enabled=bool(row["enabled"]),
            vlm=build("vlm"),
            fast=build("fast"),
            pro=build("pro"),
        )

    # ---- CRUD ----

    def create(self, group: ModelGroup) -> ModelGroup:
        """创建模型组；返回脱敏后的实体（api_key 置空）。"""
        group.id = uuid.uuid4().hex
        models = self._serialize_models(group)
        now = _now()
        with self.storage.connection() as conn:
            conn.execute(
                "INSERT INTO model_groups (id, name, enabled, models, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (group.id, group.name, int(group.enabled), models, now, now),
            )
        # 重新读取并脱敏，避免把明文 api_key 回传给调用方
        return self.get(group.id) or group

    def list(self) -> list[ModelGroup]:
        """列出全部模型组（api_key 脱敏）。"""
        with self.storage.connection() as conn:
            rows = conn.execute("SELECT * FROM model_groups ORDER BY created_at").fetchall()
        return [self._row_to_group(r, decrypt=False) for r in rows]

    def get(self, group_id: str) -> ModelGroup | None:
        """按 id 取模型组（api_key 脱敏）；不存在返回 None。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM model_groups WHERE id = ?", (group_id,)).fetchone()
        return self._row_to_group(row, decrypt=False) if row else None

    def update(self, group_id: str, group: ModelGroup) -> ModelGroup | None:
        """更新模型组；api_key 为空的档位沿用原值。返回更新后的实体。"""
        existing = self._get_row(group_id)
        if existing is None:
            return None
        # 以现有密文为底，仅对提交了明文的档位重新加密
        models = json.loads(existing["models"])
        for tier in self._TIERS:
            cfg: ModelConfig = getattr(group, tier)
            if cfg.api_key:  # 前端留空表示不修改
                models[tier] = {
                    "base_url": cfg.base_url,
                    "api_key": crypto.encrypt(cfg.api_key),
                    "model": cfg.model,
                }
            else:
                # 保留原 key，仅更新 base_url / model
                models.setdefault(tier, {})
                models[tier]["base_url"] = cfg.base_url
                models[tier]["model"] = cfg.model
        with self.storage.connection() as conn:
            conn.execute(
                "UPDATE model_groups SET name = ?, enabled = ?, models = ?, updated_at = ? WHERE id = ?",
                (group.name, int(group.enabled), json.dumps(models, ensure_ascii=False), _now(), group_id),
            )
        return self.get(group_id)

    def delete(self, group_id: str) -> None:
        """删除模型组。"""
        with self.storage.connection() as conn:
            conn.execute("DELETE FROM model_groups WHERE id = ?", (group_id,))

    def enable(self, group_id: str) -> bool:
        """启用指定模型组，并禁用其余（保证唯一启用）。返回是否成功。"""
        with self.storage.connection() as conn:
            exists = conn.execute("SELECT 1 FROM model_groups WHERE id = ?", (group_id,)).fetchone()
            if exists is None:
                return False
            conn.execute("UPDATE model_groups SET enabled = 0")
            conn.execute("UPDATE model_groups SET enabled = 1, updated_at = ? WHERE id = ?", (_now(), group_id))
        return True

    # ---- 内部使用 ----

    def _get_row(self, group_id: str):
        """取原始数据库行（含密文）。"""
        with self.storage.connection() as conn:
            return conn.execute("SELECT * FROM model_groups WHERE id = ?", (group_id,)).fetchone()

    def get_enabled_decrypted(self) -> ModelGroup | None:
        """取当前启用的模型组（api_key 已解密，仅内部/LLM 调用使用）。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM model_groups WHERE enabled = 1").fetchone()
        return self._row_to_group(row, decrypt=True) if row else None
