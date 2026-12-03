"""SQLite 存储层：数据库初始化、建表与连接管理。

数据职责划分（对齐架构文档 v0.2）：
- SQLite 存应用配置数据（lead_agents / model_groups / skills / mcp_servers / sessions）。
- 用户画像、长期记忆存 JSON 文件；skill 脚本、工作空间存文件系统。
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path


def default_data_dir() -> Path:
    """返回应用数据目录（用户主目录下的 .fastharness）。"""
    return Path.home() / ".fastharness"


class Storage:
    """SQLite 存储：负责建库建表，并提供连接。

    属性:
        db_path: 数据库文件路径，默认 ``~/.fastharness/fastharness.db``。
    """

    # 五张表的建表语句；幂等（IF NOT EXISTS），可在启动时重复执行。
    _SCHEMA: str = """
    CREATE TABLE IF NOT EXISTS lead_agents (
        id                   TEXT PRIMARY KEY,      -- UUID 主键
        name                 TEXT NOT NULL,         -- 名称
        description          TEXT DEFAULT '',       -- 一句话描述
        workspace            TEXT DEFAULT '',       -- 工作空间路径
        authorized_dirs      TEXT DEFAULT '[]',     -- JSON 数组：授权目录
        model_group_id       TEXT,                  -- 关联 model_groups.id
        enabled_skill_ids    TEXT DEFAULT '[]',     -- JSON 数组：授权使用的 skill
        authorized_mcp_tools TEXT DEFAULT '[]',     -- JSON 数组：授权使用的 MCP 工具名
        is_builtin           INTEGER DEFAULT 0,     -- 是否内置（内置不可删除，仅授权目录/技能/工具可改）
        created_at           TEXT,
        updated_at           TEXT
    );

    CREATE TABLE IF NOT EXISTS model_groups (
        id         TEXT PRIMARY KEY,               -- UUID 主键
        name       TEXT NOT NULL,                  -- 名称
        enabled    INTEGER DEFAULT 0,              -- 是否启用（应用层保证唯一启用）
        models     TEXT DEFAULT '{}',              -- JSON {vlm:{base_url,api_key,model}, fast:{...}, pro:{...}}
        created_at TEXT,
        updated_at TEXT
    );

    CREATE TABLE IF NOT EXISTS skills (
        id                        TEXT PRIMARY KEY,   -- UUID 主键
        name                      TEXT NOT NULL,      -- 名称
        description               TEXT DEFAULT '',    -- 描述（命中判断用）
        instructions              TEXT DEFAULT '',    -- 完整指令
        params                    TEXT DEFAULT '{}',  -- JSON：参数/输入定义
        author                    TEXT DEFAULT '',
        version                   TEXT DEFAULT '',
        scripts_dir               TEXT DEFAULT '',    -- 脚本文件目录
        authorized_lead_agent_ids TEXT DEFAULT '',    -- JSON 数组；空字符串 = 默认授权全部
        enabled                   INTEGER DEFAULT 1,  -- 是否启用
        created_at                TEXT,
        updated_at                TEXT
    );

    CREATE TABLE IF NOT EXISTS mcp_servers (
        id         TEXT PRIMARY KEY,                 -- UUID 主键
        name       TEXT NOT NULL,                    -- 名称
        transport  TEXT NOT NULL,                    -- stdio / sse / streamable_http
        config     TEXT DEFAULT '{}',                -- JSON：{command,args} 或 {url}
        enabled    INTEGER DEFAULT 1,                -- 是否启用
        created_at TEXT,
        updated_at TEXT
    );

    CREATE TABLE IF NOT EXISTS sessions (
        id            TEXT PRIMARY KEY,              -- UUID 主键
        lead_agent_id TEXT,                          -- 关联 lead_agents.id
        title         TEXT DEFAULT '',               -- 会话标题
        messages      TEXT DEFAULT '[]',             -- JSON：短期记忆 [{role,content}]，只记输入/输出
        status        TEXT DEFAULT 'active',         -- active / closed
        created_at    TEXT,
        updated_at    TEXT
    );

    CREATE TABLE IF NOT EXISTS settings (
        key   TEXT PRIMARY KEY,       -- 配置键
        value TEXT DEFAULT ''         -- 配置值
    );
    """

    def __init__(self, db_path: Path | None = None) -> None:
        """初始化存储。

        参数:
            db_path: 数据库文件路径；为空时用 ``~/.fastharness/fastharness.db``。
        """
        self.db_path: Path = db_path or (default_data_dir() / "fastharness.db")

    def connect(self) -> sqlite3.Connection:
        """打开一个数据库连接，行以 sqlite3.Row 形式返回。"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def init_schema(self) -> None:
        """创建五张表（幂等，可重复执行），并做轻量迁移。"""
        conn = self.connect()
        try:
            conn.executescript(self._SCHEMA)
            # 迁移：旧版 lead_agents 表缺少新列时补充
            cols = [r[1] for r in conn.execute("PRAGMA table_info(lead_agents)").fetchall()]
            if "description" not in cols:
                conn.execute("ALTER TABLE lead_agents ADD COLUMN description TEXT DEFAULT ''")
            if "authorized_mcp_tools" not in cols:
                conn.execute("ALTER TABLE lead_agents ADD COLUMN authorized_mcp_tools TEXT DEFAULT '[]'")
            if "is_builtin" not in cols:
                conn.execute("ALTER TABLE lead_agents ADD COLUMN is_builtin INTEGER DEFAULT 0")
            conn.commit()
        finally:
            conn.close()

    @contextmanager
    def connection(self):
        """上下文管理器：打开连接，成功提交、异常回滚，最后关闭。"""
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
