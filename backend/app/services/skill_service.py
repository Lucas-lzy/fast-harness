"""Skill 服务：CRUD、授权查询、包导入。"""

from __future__ import annotations

import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.infra.storage import Storage, default_data_dir
from backend.models.skill import Skill


def _now() -> str:
    """返回当前 UTC 时间的 ISO 字符串。"""
    return datetime.now(timezone.utc).isoformat()


class SkillService:
    """Skill 的业务逻辑：CRUD、授权查询、目录/zip 导入。"""

    def __init__(self, storage: Storage | None = None, data_dir: Path | None = None) -> None:
        """初始化服务。

        参数:
            storage: 存储实例；缺省用默认 Storage。
            data_dir: 数据目录（skill 文件所在）；缺省用 ``~/.fastharness``。
        """
        self.storage = storage or Storage()
        self.data_dir = data_dir or default_data_dir()

    def _row_to_skill(self, row) -> Skill:
        """数据库行转 Skill。"""
        return Skill(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            instructions=row["instructions"],
            params=json.loads(row["params"] or "{}"),
            author=row["author"],
            version=row["version"],
            scripts_dir=row["scripts_dir"],
            authorized_lead_agent_ids=json.loads(row["authorized_lead_agent_ids"] or "[]"),
            enabled=bool(row["enabled"]),
        )

    def create(self, skill: Skill) -> Skill:
        """创建 skill，返回带 id 的实体（id 为空时自动生成）。"""
        if not skill.id:
            skill.id = uuid.uuid4().hex
        now = _now()
        with self.storage.connection() as conn:
            conn.execute(
                "INSERT INTO skills (id, name, description, instructions, params, author, version, "
                "scripts_dir, authorized_lead_agent_ids, enabled, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    skill.id, skill.name, skill.description, skill.instructions,
                    json.dumps(skill.params, ensure_ascii=False), skill.author, skill.version,
                    skill.scripts_dir, json.dumps(skill.authorized_lead_agent_ids, ensure_ascii=False),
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
        """按 id 取 skill。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM skills WHERE id = ?", (skill_id,)).fetchone()
        return self._row_to_skill(row) if row else None

    def get_by_name(self, name: str) -> Skill | None:
        """按名称取 skill。"""
        with self.storage.connection() as conn:
            row = conn.execute("SELECT * FROM skills WHERE name = ?", (name,)).fetchone()
        return self._row_to_skill(row) if row else None

    def update(self, skill_id: str, skill: Skill) -> Skill | None:
        """更新 skill（元数据与指令）。"""
        if self.get(skill_id) is None:
            return None
        with self.storage.connection() as conn:
            conn.execute(
                "UPDATE skills SET name = ?, description = ?, instructions = ?, params = ?, "
                "author = ?, version = ?, authorized_lead_agent_ids = ?, enabled = ?, updated_at = ? "
                "WHERE id = ?",
                (
                    skill.name, skill.description, skill.instructions,
                    json.dumps(skill.params, ensure_ascii=False), skill.author, skill.version,
                    json.dumps(skill.authorized_lead_agent_ids, ensure_ascii=False),
                    int(skill.enabled), _now(), skill_id,
                ),
            )
        return self.get(skill_id)

    def delete(self, skill_id: str) -> None:
        """删除 skill（含脚本目录）。"""
        skill = self.get(skill_id)
        if skill is None:
            return
        with self.storage.connection() as conn:
            conn.execute("DELETE FROM skills WHERE id = ?", (skill_id,))
        if skill.scripts_dir and Path(skill.scripts_dir).exists():
            shutil.rmtree(skill.scripts_dir, ignore_errors=True)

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
        """导入 skill 包（目录，含 skill.json + instructions.md + 可选 scripts/）。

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

        skill_id = uuid.uuid4().hex
        scripts_dir = str(self.data_dir / "skills" / skill_id / "scripts")
        src_scripts = pkg / "scripts"
        if src_scripts.exists():
            Path(scripts_dir).mkdir(parents=True, exist_ok=True)
            shutil.copytree(src_scripts, scripts_dir, dirs_exist_ok=True)

        return self.create(Skill(
            id=skill_id,
            name=manifest.get("name", pkg.name),
            description=manifest.get("description", ""),
            instructions=instructions,
            params=manifest.get("params", {}),
            author=manifest.get("author", ""),
            version=manifest.get("version", ""),
            scripts_dir=scripts_dir,
        ))
