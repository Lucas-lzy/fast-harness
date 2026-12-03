"""MCP server 服务：CRUD + api_key 加解密。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from backend.infra.storage import Storage
from backend.models.mcp_server import MCPServer
from backend.security import crypto


def _now() -> str:
    """返回当前 UTC 时间的 ISO 字符串。"""
    return datetime.now(timezone.utc).isoformat()


class MCPService:
    """MCP server 的业务逻辑：CRUD + config 里 api_key 的加解密。"""

    def __init__(self, storage: Storage | None = None) -> None:
        """初始化服务。

        参数:
            storage: 存储实例；缺省用默认 Storage。
        """
        self.storage = storage or Storage()

    def _row_to_server(self, row, decrypt: bool = False) -> MCPServer:
        config = json.loads(row["config"] or "{}")
        return MCPServer(
            id=row["id"],
            name=row["name"],
            transport=row["transport"],
            config=self._decrypt_config(config) if decrypt else self._mask_config(config),
            enabled=bool(row["enabled"]),
        )

    @staticmethod
    def _mask_config(config: dict) -> dict:
        """对外脱敏：api_key 置空。"""
        c = dict(config)
        c["api_key"] = ""
        return c

    @staticmethod
    def _encrypt_config(config: dict) -> dict:
        """存库前：非空 api_key 加密。"""
        c = dict(config)
        if c.get("api_key"):
            c["api_key"] = crypto.encrypt(c["api_key"])
        return c

    @staticmethod
    def _decrypt_config(config: dict) -> dict:
        """内部使用：解密 api_key。"""
        c = dict(config)
        if c.get("api_key"):
            c["api_key"] = crypto.decrypt(c["api_key"])
        return c

    def create(self, server: MCPServer) -> MCPServer:
        """创建 MCP server（api_key 加密入库，返回脱敏后的实体）。"""
        server.id = uuid.uuid4().hex
        now = _now()
        with self.storage.connection() as conn:
            conn.execute(
                "INSERT INTO mcp_servers (id, name, transport, config, enabled, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (server.id, server.name, server.transport, json.dumps(self._encrypt_config(server.config)), int(server.enabled), now, now),
            )
        # 重新读取并脱敏，避免把明文 api_key 回传给调用方
        return self.get(server.id) or server

    def list(self) -> list[MCPServer]:
        """列出全部 MCP server（api_key 脱敏）。"""
        with self.storage.connection() as conn:
            rows = conn.execute("SELECT * FROM mcp_servers ORDER BY created_at").fetchall()
        return [self._row_to_server(r) for r in rows]

    def get(self, server_id: str) -> MCPServer | None:
        """按 id 取 MCP server（api_key 脱敏）。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM mcp_servers WHERE id = ?", (server_id,)).fetchone()
        return self._row_to_server(row) if row else None

    def get_decrypted(self, server_id: str) -> MCPServer | None:
        """按 id 取 MCP server（api_key 解密，仅内部调用使用）。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM mcp_servers WHERE id = ?", (server_id,)).fetchone()
        return self._row_to_server(row, decrypt=True) if row else None

    def update(self, server_id: str, server: MCPServer) -> MCPServer | None:
        """更新 MCP server（api_key 留空则沿用原值）。"""
        existing = self.get_decrypted(server_id)
        if existing is None:
            return None
        config = dict(server.config)
        if not config.get("api_key") and existing.config.get("api_key"):
            config["api_key"] = existing.config["api_key"]
        with self.storage.connection() as conn:
            conn.execute(
                "UPDATE mcp_servers SET name = ?, transport = ?, config = ?, enabled = ?, updated_at = ? WHERE id = ?",
                (server.name, server.transport, json.dumps(self._encrypt_config(config)), int(server.enabled), _now(), server_id),
            )
        return self.get(server_id)

    def delete(self, server_id: str) -> None:
        """删除 MCP server。"""
        with self.storage.connection() as conn:
            conn.execute("DELETE FROM mcp_servers WHERE id = ?", (server_id,))
