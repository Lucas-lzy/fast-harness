"""Skill 服务：CRUD、授权查询、包导入、SKILL.md 文件读写。

目录结构（每个 skill）：
    ~/.fastharness/skills/<id>/
    ├─ SKILL.md       # 必需：frontmatter(元数据) + 指令
    ├─ scripts/       # 可选：可执行代码
    ├─ references/    # 可选：文档资料
    └─ assets/        # 可选：模板、资源
"""

from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.infra.storage import Storage, default_data_dir
from backend.models.skill import Skill

# skill 的可选子目录（temp 用于 LLM 交互时的临时/中间资源）
_SUBDIRS = ("scripts", "references", "assets", "temp")


def _now() -> str:
    """返回当前 UTC 时间的 ISO 字符串。"""
    return datetime.now(timezone.utc).isoformat()


# 非法 Windows 文件名字符
_ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _sanitize_name(name: str) -> str:
    """把名称转成安全的目录名。"""
    s = _ILLEGAL_CHARS.sub('_', name).strip().rstrip('.')
    return s or 'skill'


class SkillService:
    """Skill 的业务逻辑：SQLite 存结构化字段，SKILL.md 存指令+元数据。"""

    def __init__(self, storage: Storage | None = None, data_dir: Path | None = None) -> None:
        """初始化服务。

        参数:
            storage: 存储实例；缺省用默认 Storage。
            data_dir: 数据目录；缺省用 ``~/.fastharness``。
        """
        self.storage = storage or Storage()
        self.data_dir = data_dir or default_data_dir()

    def _skill_dir(self, skill_id: str) -> Path:
        """skill 根目录（创建时按名称命名，存于 scripts_dir）。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT scripts_dir FROM skills WHERE id = ?", (skill_id,)).fetchone()
        if row and row["scripts_dir"]:
            return Path(row["scripts_dir"])
        return self.data_dir / "skills" / skill_id

    def _ensure_subdirs(self, d: Path) -> None:
        """补齐资源包子目录（含 temp），幂等。"""
        for sub in _SUBDIRS:
            (d / sub).mkdir(parents=True, exist_ok=True)

    def _skill_md(self, skill: Skill) -> str:
        """把 skill 组装成 SKILL.md 内容（frontmatter + 指令）。"""
        return f"---\nname: {skill.name}\ndescription: {skill.description}\n---\n\n{skill.instructions}".strip() + "\n"

    @staticmethod
    def _parse_skill_md(content: str) -> str:
        """从 SKILL.md 提取指令正文（frontmatter 之后的部分）。"""
        text = content.strip()
        if text.startswith("---"):
            parts = text.split("---", 2)
            if len(parts) >= 3:
                return parts[2].strip()
        return text

    def _row_to_skill(self, row) -> Skill:
        """数据库行转 Skill（结构化字段，instructions 稍后从 SKILL.md 读）。"""
        return Skill(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            instructions="",
            params=json.loads(row["params"] or "{}"),
            author=row["author"],
            version=row["version"],
            scripts_dir=row["scripts_dir"],
            authorized_lead_agent_ids=json.loads(row["authorized_lead_agent_ids"] or "[]"),
            enabled=bool(row["enabled"]),
        )

    def create(self, skill: Skill) -> Skill:
        """创建 skill：建目录 + SKILL.md + 子目录 + 入库。"""
        skill.id = uuid.uuid4().hex
        base = self.data_dir / "skills"
        folder = _sanitize_name(skill.name)
        d = base / folder
        if d.exists():
            d = base / f"{folder}-{skill.id[:8]}"
        self._ensure_subdirs(d)
        (d / "SKILL.md").write_text(self._skill_md(skill), encoding="utf-8")

        now = _now()
        with self.storage.connection() as conn:
            conn.execute(
                "INSERT INTO skills (id, name, description, instructions, params, author, version, "
                "scripts_dir, authorized_lead_agent_ids, enabled, created_at, updated_at) "
                "VALUES (?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    skill.id, skill.name, skill.description,
                    json.dumps(skill.params, ensure_ascii=False), skill.author, skill.version,
                    str(d), json.dumps(skill.authorized_lead_agent_ids, ensure_ascii=False),
                    int(skill.enabled), now, now,
                ),
            )
        return skill

    def list(self) -> list[Skill]:
        """列出全部 skill。"""
        with self.storage.connection() as conn:
            rows = conn.execute("SELECT * FROM skills ORDER BY created_at").fetchall()
        return [self._row_to_skill(r) for r in rows]

    def get(self, skill_id: str) -> Skill | None:
        """按 id 取 skill（含 SKILL.md 的指令）。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM skills WHERE id = ?", (skill_id,)).fetchone()
        if row is None:
            return None
        skill = self._row_to_skill(row)
        md_path = self._skill_dir(skill_id) / "SKILL.md"
        if md_path.exists():
            skill.instructions = self._parse_skill_md(md_path.read_text(encoding="utf-8"))
        return skill

    def get_by_name(self, name: str) -> Skill | None:
        """按名称取 skill。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM skills WHERE name = ?", (name,)).fetchone()
        if row is None:
            return None
        skill = self._row_to_skill(row)
        md_path = self._skill_dir(skill.id) / "SKILL.md"
        if md_path.exists():
            skill.instructions = self._parse_skill_md(md_path.read_text(encoding="utf-8"))
        return skill

    def update(self, skill_id: str, skill: Skill) -> Skill | None:
        """更新 skill（结构化字段 + SKILL.md）。"""
        if self.get(skill_id) is None:
            return None
        with self.storage.connection() as conn:
            conn.execute(
                "UPDATE skills SET name = ?, description = ?, params = ?, author = ?, version = ?, "
                "authorized_lead_agent_ids = ?, enabled = ?, updated_at = ? WHERE id = ?",
                (
                    skill.name, skill.description, json.dumps(skill.params, ensure_ascii=False),
                    skill.author, skill.version, json.dumps(skill.authorized_lead_agent_ids, ensure_ascii=False),
                    int(skill.enabled), _now(), skill_id,
                ),
            )
        (self._skill_dir(skill_id) / "SKILL.md").write_text(self._skill_md(skill), encoding="utf-8")
        return self.get(skill_id)

    def delete(self, skill_id: str) -> None:
        """删除 skill（含目录）。"""
        if self.get(skill_id) is None:
            return
        # 先解析出资源包目录，再删行；否则删行后 _skill_dir 读不到 scripts_dir，会退化为 skills/<id> 而漏删真实目录
        skill_dir = self._skill_dir(skill_id)
        with self.storage.connection() as conn:
            conn.execute("DELETE FROM skills WHERE id = ?", (skill_id,))
        shutil.rmtree(skill_dir, ignore_errors=True)

    def list_for_lead(self, lead_agent_id: str) -> list[Skill]:
        """返回对某 lead agent 授权的 skill（enabled 且授权含该 lead，或默认授权全部）。"""
        result = []
        for s in self.list():
            if not s.enabled:
                continue
            if not s.authorized_lead_agent_ids or lead_agent_id in s.authorized_lead_agent_ids:
                result.append(s)
        return result

    def import_skill(self, package_dir: str) -> Skill:
        """导入 skill 包（目录，含 skill.json + instructions.md + 可选 scripts/ 等）。

        参数:
            package_dir: 包目录路径。

        返回:
            创建的 Skill。
        """
        pkg = Path(package_dir)
        manifest_path = pkg / "skill.json"
        if not manifest_path.exists():
            raise ValueError("缺少 skill.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        instructions = (pkg / "instructions.md").read_text(encoding="utf-8") if (pkg / "instructions.md").exists() else ""

        skill = self.create(Skill(
            name=manifest.get("name", pkg.name),
            description=manifest.get("description", ""),
            instructions=instructions,
            params=manifest.get("params", {}),
            author=manifest.get("author", ""),
            version=manifest.get("version", ""),
        ))
        # 复制可选子目录
        d = self._skill_dir(skill.id)
        for sub in _SUBDIRS:
            src = pkg / sub
            if src.exists():
                shutil.copytree(src, d / sub, dirs_exist_ok=True)
        return skill

    # ---- 文件操作（供详情页目录树/文件读取） ----

    def list_files(self, skill_id: str) -> list[dict]:
        """列出 skill 目录下所有文件与目录（含空目录）。

        返回 [{path, is_dir}]，path 用 / 分隔。
        """
        d = self._skill_dir(skill_id)
        if not d.exists():
            return []
        self._ensure_subdirs(d)  # 历史 skill 补齐 temp/ 等子目录
        entries = []
        for p in d.rglob("*"):
            rel = str(p.relative_to(d)).replace("\\", "/")
            entries.append({"path": rel, "is_dir": p.is_dir()})
        # 目录在前，同类型按路径排序
        entries.sort(key=lambda e: (not e["is_dir"], e["path"]))
        return entries

    def _resolve_within(self, skill_id: str, path: str) -> Path:
        """把相对路径解析到 skill 目录内，越界（../ 逃逸）时抛 ValueError。"""
        skill_dir = self._skill_dir(skill_id).resolve()
        file_path = (skill_dir / path).resolve()
        if not file_path.is_relative_to(skill_dir):
            raise ValueError("路径越界")
        return file_path

    def read_file(self, skill_id: str, path: str) -> str:
        """读取 skill 目录下的一个文本文件（拒绝越界路径）。"""
        file_path = self._resolve_within(skill_id, path)
        return file_path.read_text(encoding="utf-8", errors="replace")

    def write_file(self, skill_id: str, path: str, content: str) -> None:
        """写入 skill 目录下的一个文件（拒绝越界路径）。"""
        file_path = self._resolve_within(skill_id, path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
