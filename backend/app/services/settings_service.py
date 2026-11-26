"""系统设置服务：键值存储（如 UI 主题）。"""

from __future__ import annotations

from backend.infra.storage import Storage


class SettingsService:
    """系统设置的键值存取。"""

    def __init__(self, storage: Storage | None = None) -> None:
        """初始化服务。

        参数:
            storage: 存储实例；缺省用默认 Storage。
        """
        self.storage = storage or Storage()

    def get(self, key: str, default: str | None = None) -> str | None:
        """读取一个配置值。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set(self, key: str, value: str) -> None:
        """写入一个配置值（存在则覆盖）。"""
        with self.storage.connection() as conn:
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))

    def get_all(self) -> dict[str, str]:
        """读取全部配置。"""
        with self.storage.connection() as conn:
            rows = conn.execute("SELECT * FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows}
