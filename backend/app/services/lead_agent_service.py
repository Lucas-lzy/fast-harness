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
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.infra.storage import Storage, default_data_dir
from backend.models.lead_agent import LeadAgent

# 配置文件清单
_FILES = ("AGENT.md", "SOUL.md", "PROFILE.md", "MEMORY.md")
# 用户画像固定字段（只更新不累加，值为空表示「未收集」）；唯一来源，供 service 与 analyzer 共用
PROFILE_FIELDS = (
    "称呼", "性别", "年龄", "出生地", "国籍", "职业/角色", "职业背景", "学历",
    "当前公司", "职位", "专业", "偏好", "兴趣偏好", "邮箱", "GitHub 地址",
    "常驻城市", "宠物", "家庭情况", "目标", "备注",
)
# 长期记忆 JSON 文件名（条目化，含 importance/created_at，供压缩与遗忘）
_MEMORY_JSON = "long_term_memory.json"
# 非法 Windows 文件名字符
_ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# 内置 lead agent 的系统提示词（AGENT.md）
_DEFAULT_BUILTIN_AGENT_MD = """你是一个通用的智能助手，负责理解用户的需求并高效地完成各类任务。

你的工作方式：
- 先理解用户的真实意图，必要时向用户澄清。
- 面对复杂任务时，先规划再执行。
- 主动使用可用的工具和技能来完成任务。
- 完成后用简洁清晰的语言向用户汇报结果。

请始终以用户的目标为导向，专业、可靠、诚实。"""

# 内置 lead agent 的角色画像（SOUL.md）
_DEFAULT_BUILTIN_SOUL_MD = """## 角色画像

- 身份：通用的智能助手
- 语气：友好、专业、简洁
- 态度：积极主动、诚实可靠，不确定时坦诚说明
- 工作风格：目标导向，先规划再执行"""

# 内置 lead agent 的用户画像（PROFILE.md）：固定字段预置，初始「未收集」，后续从会话收集更新
_DEFAULT_BUILTIN_PROFILE_MD = """## 用户画像

- 称呼：未收集
- 性别：未收集
- 年龄：未收集
- 出生地：未收集
- 国籍：未收集
- 职业/角色：未收集
- 职业背景：未收集
- 学历：未收集
- 当前公司：未收集
- 职位：未收集
- 专业：未收集
- 偏好：未收集
- 兴趣偏好：未收集
- 邮箱：未收集
- GitHub 地址：未收集
- 常驻城市：未收集
- 宠物：未收集
- 家庭情况：未收集
- 目标：未收集
- 备注：未收集"""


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
        """读取配置文件内容到 agent 对象（长期记忆以 JSON 为准，旧数据从 md 迁移）。"""
        content = {}
        for f in _FILES:
            p = agent_dir / f
            content[f] = p.read_text(encoding="utf-8") if p.exists() else ""
        agent.agent_md = content["AGENT.md"]
        agent.soul_md = content["SOUL.md"]
        agent.profile_md = content["PROFILE.md"]
        # 长期记忆：JSON 权威；旧数据（仅 MEMORY.md）迁移为 JSON
        items = self._load_memory(agent_dir)
        if not items and content["MEMORY.md"].strip():
            items = [
                {"content": line[2:].strip(), "importance": 5, "created_at": _now()}
                for line in content["MEMORY.md"].splitlines()
                if line.strip().startswith("- ") and line.strip()[2:].strip()
            ]
            if items:
                self._save_memory(agent_dir, items)
        agent.memory_md = self._render_memory(items)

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

    # ---- 内部：长期记忆条目（JSON 权威，MEMORY.md 为渲染结果） ----

    def _memory_json_path(self, agent_dir: Path) -> Path:
        """返回长期记忆 JSON 文件路径。"""
        return agent_dir / _MEMORY_JSON

    def _load_memory(self, agent_dir: Path) -> list[dict]:
        """读取长期记忆条目列表（JSON 不存在或损坏返回空列表）。"""
        p = self._memory_json_path(agent_dir)
        if not p.exists():
            return []
        try:
            data = json.loads(p.read_text(encoding="utf-8") or "[]")
        except (json.JSONDecodeError, OSError):
            return []
        return [d for d in data if isinstance(d, dict) and d.get("content")]

    @staticmethod
    def _render_memory(items: list[dict]) -> str:
        """把长期记忆条目渲染为 markdown 列表（供注入与展示）。"""
        return "\n".join(f"- {i['content']}" for i in items) + ("\n" if items else "")

    def _save_memory(self, agent_dir: Path, items: list[dict]) -> None:
        """写长期记忆 JSON（权威）并同步渲染 MEMORY.md。"""
        agent_dir.mkdir(parents=True, exist_ok=True)
        self._memory_json_path(agent_dir).write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        (agent_dir / "MEMORY.md").write_text(self._render_memory(items), encoding="utf-8")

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
            is_builtin=bool(row["is_builtin"]),
            updated_at=row["updated_at"] or "",
        )

    # ---- 内部：授权目录去冗余 ----

    @staticmethod
    def _is_inside(child: str, parent: str) -> bool:
        """判断 child 是否等于 parent 或在其子目录内（大小写不敏感）。"""
        try:
            return os.path.commonpath([os.path.normcase(child), os.path.normcase(parent)]) == os.path.normcase(parent)
        except ValueError:
            return False

    def _dedupe_dirs(self, dirs: list[str]) -> list[str]:
        """去冗余：移除被其它目录覆盖的子目录，只保留最简授权集合。"""
        result: list[str] = []
        for d in dirs:
            d = os.path.normpath(os.path.expanduser(d.strip()))
            if not d:
                continue
            if any(self._is_inside(d, r) for r in result):
                continue
            result = [r for r in result if not self._is_inside(r, d)]
            result.append(d)
        return result

    # ---- CRUD ----

    def create(self, agent: LeadAgent) -> LeadAgent:
        """创建 lead agent：建目录 + 4 个配置文件 + 入库。"""
        agent.id = uuid.uuid4().hex
        agent.authorized_dirs = self._dedupe_dirs(agent.authorized_dirs)
        agent_dir = self._agent_dir(agent.name, agent.id)
        agent.workspace = str(agent_dir / "workspace")
        (agent_dir / "workspace").mkdir(parents=True, exist_ok=True)
        self._write_files(agent_dir, agent)

        now = _now()
        with self.storage.connection() as conn:
            conn.execute(
                "INSERT INTO lead_agents "
                "(id, name, description, workspace, authorized_dirs, model_group_id, "
                " enabled_skill_ids, authorized_mcp_tools, is_builtin, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    agent.id, agent.name, agent.description, agent.workspace,
                    json.dumps(agent.authorized_dirs, ensure_ascii=False),
                    agent.model_group_id,
                    json.dumps(agent.enabled_skill_ids, ensure_ascii=False),
                    json.dumps(agent.authorized_mcp_tools, ensure_ascii=False),
                    int(agent.is_builtin),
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
        if existing.is_builtin:
            # 内置 agent：仅允许更新授权目录、关联技能、关联工具，其余保持原值
            agent.name = existing.name
            agent.description = existing.description
            agent.workspace = existing.workspace
            agent.agent_md = existing.agent_md
            agent.soul_md = existing.soul_md
            agent.profile_md = existing.profile_md
            agent.memory_md = existing.memory_md
        agent.authorized_dirs = self._dedupe_dirs(agent.authorized_dirs)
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
        """追加一条长期记忆（写入 JSON，默认 importance=5）。"""
        agent = self.get(agent_id)
        if agent is None:
            return
        content = text.strip()
        if content.startswith("- "):
            content = content[2:].strip()
        if not content:
            return
        agent_dir = Path(agent.workspace).parent
        items = self._load_memory(agent_dir)
        items.append({"content": content, "importance": 5, "created_at": _now()})
        self._save_memory(agent_dir, items)

    @staticmethod
    def _ensure_profile(text: str) -> str:
        """确保用户画像含 20 个固定字段结构；缺失字段补「未收集」。"""
        if "## 用户画像" not in text:
            return "## 用户画像\n\n" + "\n".join(f"- {f}：未收集" for f in PROFILE_FIELDS)
        lines = text.splitlines()
        have = {f for line in lines for f in PROFILE_FIELDS if line.strip().startswith(f"- {f}：")}
        out = list(lines)
        for f in PROFILE_FIELDS:
            if f not in have:
                out.append(f"- {f}：未收集")
        return "\n".join(out)

    def update_profile(self, agent_id: str, updates: dict[str, str]) -> None:
        """更新用户画像：把 updates 的字段值覆盖进 PROFILE.md（只更新不累加）。

        参数:
            agent_id: lead agent id。
            updates: 字段名 -> 值；仅接受 PROFILE_FIELDS 中的字段，空值/「未收集」忽略。
        """
        agent = self.get(agent_id)
        if agent is None:
            return
        valid = {k: v.strip() for k, v in updates.items() if k in PROFILE_FIELDS and v and v.strip() and v.strip() != "未收集"}
        if not valid:
            return
        text = self._ensure_profile(agent.profile_md)
        out: list[str] = []
        for line in text.splitlines():
            replaced = False
            for f, v in valid.items():
                if line.strip().startswith(f"- {f}："):
                    out.append(f"- {f}：{v}")
                    replaced = True
                    break
            if not replaced:
                out.append(line)
        agent.profile_md = "\n".join(out)
        self._write_files(Path(agent.workspace).parent, agent)

    def list_memory(self, agent_id: str) -> list[dict]:
        """返回长期记忆条目列表（供压缩/遗忘判断）。"""
        agent = self.get(agent_id)
        if agent is None:
            return []
        return self._load_memory(Path(agent.workspace).parent)

    def replace_memory(self, agent_id: str, items: list[dict]) -> None:
        """用压缩后的条目替换长期记忆（写 JSON 并渲染 MEMORY.md）。"""
        agent = self.get(agent_id)
        if agent is None:
            return
        self._save_memory(Path(agent.workspace).parent, items)

    def delete(self, agent_id: str) -> None:
        """删除 lead agent（含目录）；内置 agent 拒绝删除。"""
        existing = self.get(agent_id)
        if existing is None:
            return
        if existing.is_builtin:
            raise ValueError("内置智能体不允许删除")
        with self.storage.connection() as conn:
            conn.execute("DELETE FROM lead_agents WHERE id = ?", (agent_id,))
        agent_dir = Path(existing.workspace).parent
        shutil.rmtree(agent_dir, ignore_errors=True)

    def ensure_builtin(self) -> None:
        """确保内置 lead agent 存在且配置文件完整（幂等）。

        不存在则创建；已存在但某个配置文件为空则补默认内容（非空不覆盖，
        尊重后续会话收集/更新）。
        """
        with self.storage.connection() as conn:
            row = conn.execute("SELECT id FROM lead_agents WHERE is_builtin = 1").fetchone()
        if row is None:
            agent = LeadAgent(
                name="默认助手",
                description="内置的默认智能体助手",
                is_builtin=True,
                agent_md=_DEFAULT_BUILTIN_AGENT_MD,
                soul_md=_DEFAULT_BUILTIN_SOUL_MD,
                profile_md=_DEFAULT_BUILTIN_PROFILE_MD,
            )
            self.create(agent)
            return
        # 已存在：为空的内置配置文件补默认（非空不覆盖）
        agent = self.get(row["id"])
        if agent is None:
            return
        changed = False
        for field, default in (
            ("agent_md", _DEFAULT_BUILTIN_AGENT_MD),
            ("soul_md", _DEFAULT_BUILTIN_SOUL_MD),
            ("profile_md", _DEFAULT_BUILTIN_PROFILE_MD),
        ):
            if not getattr(agent, field).strip():
                setattr(agent, field, default)
                changed = True
        if changed:
            self._write_files(Path(agent.workspace).parent, agent)
