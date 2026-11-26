"""Lead agent 服务：CRUD + 配置文件读写。

目录结构（每个 lead agent）：
    ~/.fastharness/agents/<名称>/
    ├─ workspace/        # 工作空间（临时文件、python 脚本）
    ├─ AGENT.md          # 系统提示词
    ├─ SOUL.md           # lead 画像
    ├─ PROFILE.md        # 用户画像
    └─ MEMORY.md         # 长期记忆

数据库只存结构化字段，这 4 个文件是唯一数据源。
"""

from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.infra.storage import Storage, default_data_dir
from backend.models.lead_agent import LeadAgent

# 配置文件清单
_FILES = ("AGENT.md", "SOUL.md", "PROFILE.md", "MEMORY.md")
# 非法 Windows 文件名字符
_ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _now() -> str:
    """返回当前 UTC 时间的 ISO 字符串。"""
    return datetime.now(timezone.utc).isoformat()


def _sanitize_name(name: str) -> str:
    """把名称转成安全的文件夹名。"""
    s = _ILLEGAL_CHARS.sub('_', name).strip().rstrip('.')
    return s or 'agent'


class LeadAgentService:
    """Lead agent 的业务逻辑：SQLite 存结构化字段，文件存提示词/画像/记忆。"""

    def __init__(self, storage: Storage | None = None, data_dir: Path | None = None) -> None:
        """初始化服务。

        参数:
            storage: 存储实例；缺省用默认 Storage。
            data_dir: 数据目录；缺省用 ``~/.fastharness``。
        """
        self.storage = storage or Storage()
        self.data_dir = data_dir or default_data_dir()

    # ---- 内部：目录与文件 ----

    def _agent_dir(self, name: str, agent_id: str) -> Path:
        """生成 agent 目录（名称命名，重名加短 id）。"""
        base = self.data_dir / "agents"
        folder = _sanitize_name(name)
        path = base / folder
        if path.exists():
            path = base / f"{folder}-{agent_id[:8]}"
        return path

    def _read_files(self, agent_dir: Path, agent: LeadAgent) -> None:
        """读取 4 个配置文件内容到 agent 对象。"""
        content = {}
        for f in _FILES:
            p = agent_dir / f
            content[f] = p.read_text(encoding="utf-8") if p.exists() else ""
        agent.agent_md = content["AGENT.md"]
        agent.soul_md = content["SOUL.md"]
        agent.profile_md = content["PROFILE.md"]
        agent.memory_md = content["MEMORY.md"]

    def _write_files(self, agent_dir: Path, agent: LeadAgent) -> None:
        """把 agent 对象里的 4 个文件内容写盘。"""
        mapping = {
            "AGENT.md": agent.agent_md,
            "SOUL.md": agent.soul_md,
            "PROFILE.md": agent.profile_md,
            "MEMORY.md": agent.memory_md,
        }
        agent_dir.mkdir(parents=True, exist_ok=True)
        for f, text in mapping.items():
            (agent_dir / f).write_text(text or "", encoding="utf-8")

    def _row_to_agent(self, row) -> LeadAgent:
        """数据库行转 LeadAgent（结构化字段）。"""
        return LeadAgent(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            workspace=row["workspace"],
            authorized_dirs=json.loads(row["authorized_dirs"] or "[]"),
            model_group_id=row["model_group_id"] or "",
            enabled_skill_ids=json.loads(row["enabled_skill_ids"] or "[]"),
            authorized_mcp_tools=json.loads(row["authorized_mcp_tools"] or "[]"),
        )

    # ---- CRUD ----

    def create(self, agent: LeadAgent) -> LeadAgent:
        """创建 lead agent：建目录 + 4 个配置文件 + 入库。"""
        agent.id = uuid.uuid4().hex
        agent_dir = self._agent_dir(agent.name, agent.id)
        agent.workspace = str(agent_dir / "workspace")
        (agent_dir / "workspace").mkdir(parents=True, exist_ok=True)
        self._write_files(agent_dir, agent)

        now = _now()
        with self.storage.connection() as conn:
            conn.execute(
                "INSERT INTO lead_agents "
                "(id, name, description, workspace, authorized_dirs, model_group_id, "
                " enabled_skill_ids, authorized_mcp_tools, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    agent.id, agent.name, agent.description, agent.workspace,
                    json.dumps(agent.authorized_dirs, ensure_ascii=False),
                    agent.model_group_id,
                    json.dumps(agent.enabled_skill_ids, ensure_ascii=False),
                    json.dumps(agent.authorized_mcp_tools, ensure_ascii=False),
                    now, now,
                ),
            )
        return agent

    def list(self) -> list[LeadAgent]:
        """列出全部 lead agent（不含文件内容）。"""
        with self.storage.connection() as conn:
            rows = conn.execute("SELECT * FROM lead_agents ORDER BY created_at").fetchall()
        return [self._row_to_agent(r) for r in rows]

    def get(self, agent_id: str) -> LeadAgent | None:
        """按 id 取 lead agent（含 4 个文件内容）。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM lead_agents WHERE id = ?", (agent_id,)).fetchone()
        if row is None:
            return None
        agent = self._row_to_agent(row)
        self._read_files(Path(agent.workspace).parent, agent)
        return agent

    def update(self, agent_id: str, agent: LeadAgent) -> LeadAgent | None:
        """更新 lead agent（结构化字段 + 配置文件）。"""
        existing = self.get(agent_id)
        if existing is None:
            return None
        now = _now()
        with self.storage.connection() as conn:
            conn.execute(
                "UPDATE lead_agents SET name = ?, description = ?, workspace = ?, "
                "authorized_dirs = ?, model_group_id = ?, enabled_skill_ids = ?, "
                "authorized_mcp_tools = ?, updated_at = ? WHERE id = ?",
                (
                    agent.name, agent.description, agent.workspace,
                    json.dumps(agent.authorized_dirs, ensure_ascii=False),
                    agent.model_group_id,
                    json.dumps(agent.enabled_skill_ids, ensure_ascii=False),
                    json.dumps(agent.authorized_mcp_tools, ensure_ascii=False),
                    now, agent_id,
                ),
            )
        # 写配置文件
        self._write_files(Path(existing.workspace).parent, agent)
        return self.get(agent_id)

    def append_memory(self, agent_id: str, text: str) -> None:
        """追加一行到 MEMORY.md（长期记忆）。"""
        agent = self.get(agent_id)
        if agent is None:
            return
        agent.memory_md = (agent.memory_md.rstrip() + "\n" + text).strip() + "\n"
        self._write_files(Path(agent.workspace).parent, agent)

    def delete(self, agent_id: str) -> None:
        """删除 lead agent（含目录）。"""
        existing = self.get(agent_id)
        if existing is None:
            return
        with self.storage.connection() as conn:
            conn.execute("DELETE FROM lead_agents WHERE id = ?", (agent_id,))
        agent_dir = Path(existing.workspace).parent
        shutil.rmtree(agent_dir, ignore_errors=True)
