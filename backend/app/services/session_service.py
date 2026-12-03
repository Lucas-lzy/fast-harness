"""会话服务：会话 CRUD 与消息落盘（短期记忆持久化，支持恢复）。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from backend.infra.storage import Storage
from backend.models.session import Session


def _now() -> str:
    """返回当前 UTC 时间的 ISO 字符串。"""
    return datetime.now(timezone.utc).isoformat()


class SessionService:
    """会话的业务逻辑：创建、列表、查询、保存消息、删除。"""

    def __init__(self, storage: Storage | None = None) -> None:
        """初始化服务。

        参数:
            storage: 存储实例；缺省用默认 Storage。
        """
        self.storage = storage or Storage()

    def _row_to_session(self, row) -> Session:
        return Session(
            id=row["id"],
            lead_agent_id=row["lead_agent_id"] or "",
            title=row["title"],
            messages=json.loads(row["messages"] or "[]"),
            status=row["status"],
            updated_at=row["updated_at"] or "",
        )

    def create(self, lead_agent_id: str, title: str = "新会话") -> Session:
        """创建会话。"""
        session = Session(id=uuid.uuid4().hex, lead_agent_id=lead_agent_id, title=title, messages=[])
        now = _now()
        with self.storage.connection() as conn:
            conn.execute(
                "INSERT INTO sessions (id, lead_agent_id, title, messages, status, created_at, updated_at) "
                "VALUES (?, ?, ?, '[]', 'active', ?, ?)",
                (session.id, lead_agent_id, title, now, now),
            )
        return session

    def list(self, lead_agent_id: str | None = None) -> list[Session]:
        """列出会话（可按 lead agent 过滤），按更新时间倒序。"""
        with self.storage.connection() as conn:
            if lead_agent_id:
                rows = conn.execute(
                    "SELECT * FROM sessions WHERE lead_agent_id = ? ORDER BY updated_at DESC", (lead_agent_id,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM sessions ORDER BY updated_at DESC").fetchall()
        return [self._row_to_session(r) for r in rows]

    def get(self, session_id: str) -> Session | None:
        """按 id 取会话。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return self._row_to_session(row) if row else None

    def save_messages(self, session_id: str, messages: list[dict], title: str | None = None) -> None:
        """保存会话消息（完整对话，含工具轨迹）。"""
        now = _now()
        if title is not None:
            with self.storage.connection() as conn:
                conn.execute(
                    "UPDATE sessions SET messages = ?, title = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(messages, ensure_ascii=False), title, now, session_id),
                )
        else:
            with self.storage.connection() as conn:
                conn.execute(
                    "UPDATE sessions SET messages = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(messages, ensure_ascii=False), now, session_id),
                )

    def set_title(self, session_id: str, title: str) -> None:
        """设置会话标题。"""
        now = _now()
        with self.storage.connection() as conn:
            conn.execute("UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?", (title, now, session_id))

    def delete(self, session_id: str) -> None:
        """删除会话。"""
        with self.storage.connection() as conn:
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
