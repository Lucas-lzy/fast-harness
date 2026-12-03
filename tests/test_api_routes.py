"""API 路由测试：覆盖全部 REST 路由的 CRUD、校验与异常（L2）。

通过 conftest 的 client 夹具，把数据目录指向临时目录，不污染真实数据。
"""

from __future__ import annotations

import json

from backend.app.services.lead_agent_service import LeadAgentService


# ---- 基础 ----

def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_system_paths(client):
    r = client.get("/api/system/paths")
    assert r.status_code == 200
    body = r.json()
    assert "data_dir" in body and "agents_dir" in body


# ---- Lead agent ----

def test_lead_agents_crud(client):
    # create
    r = client.post("/api/lead-agents", json={"name": "测试助手", "description": "d"})
    assert r.status_code == 200, r.text
    agent = r.json()
    assert agent["id"] and agent["name"] == "测试助手" and agent["workspace"]

    # list
    r = client.get("/api/lead-agents")
    assert r.status_code == 200
    assert any(a["id"] == agent["id"] for a in r.json())

    # get
    r = client.get(f"/api/lead-agents/{agent['id']}")
    assert r.status_code == 200
    assert r.json()["name"] == "测试助手"

    # update
    r = client.put(f"/api/lead-agents/{agent['id']}", json={"name": "改名", "description": "d"})
    assert r.status_code == 200
    assert r.json()["name"] == "改名"

    # delete
    r = client.delete(f"/api/lead-agents/{agent['id']}")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert client.get(f"/api/lead-agents/{agent['id']}").status_code == 404


def test_lead_agent_404(client):
    assert client.get("/api/lead-agents/nope").status_code == 404
    assert client.put("/api/lead-agents/nope", json={"name": "x"}).status_code == 404
    # delete 不存在：服务静默返回 ok（不抛 404）
    assert client.delete("/api/lead-agents/nope").status_code == 200


def test_builtin_agent_delete_rejected(client):
    las = LeadAgentService()
    las.ensure_builtin()
    builtin = next(a for a in las.list() if a.is_builtin)
    r = client.delete(f"/api/lead-agents/{builtin.id}")
    assert r.status_code == 400, r.text
    assert "内置" in r.json()["detail"]


# ---- 模型组 ----

def test_model_groups_crud_and_enable_unique(client):
    # create（带 api_key，返回应脱敏）
    r = client.post("/api/model-groups", json={
        "name": "组1", "enabled": False,
        "pro": {"base_url": "https://x", "api_key": "sk-secret", "model": "m"},
    })
    assert r.status_code == 200, r.text
    g = r.json()
    assert g["id"] and g["pro"]["api_key"] == ""  # 脱敏

    # create 第二个
    g2 = client.post("/api/model-groups", json={"name": "组2"}).json()

    # enable 组1 → 组1 enabled，组2 不 enabled
    assert client.post(f"/api/model-groups/{g['id']}/enable").status_code == 200
    groups = client.get("/api/model-groups").json()
    by_id = {x["id"]: x for x in groups}
    assert by_id[g["id"]]["enabled"] is True
    assert by_id[g2["id"]]["enabled"] is False

    # get/update
    assert client.get(f"/api/model-groups/{g['id']}").status_code == 200
    r = client.put(f"/api/model-groups/{g['id']}", json={"name": "组1改"})
    assert r.status_code == 200 and r.json()["name"] == "组1改"

    # delete
    assert client.delete(f"/api/model-groups/{g['id']}").json()["ok"] is True


def test_model_group_404(client):
    assert client.get("/api/model-groups/nope").status_code == 404
    assert client.post("/api/model-groups/nope/enable").status_code == 404


# ---- 会话 ----

def test_sessions_crud(client):
    r = client.post("/api/sessions", json={"lead_agent_id": "a1", "title": "标题"})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["id"] and s["title"] == "标题"

    # 列表 + 过滤
    assert client.get("/api/sessions").status_code == 200
    r = client.get("/api/sessions", params={"lead_agent_id": "a1"})
    assert any(x["id"] == s["id"] for x in r.json())
    r = client.get("/api/sessions", params={"lead_agent_id": "other"})
    assert all(x["id"] != s["id"] for x in r.json())

    assert client.get(f"/api/sessions/{s['id']}").status_code == 200
    assert client.delete(f"/api/sessions/{s['id']}").json()["ok"] is True


def test_session_404(client):
    assert client.get("/api/sessions/nope").status_code == 404


# ---- Skill ----

def test_skills_crud(client):
    r = client.post("/api/skills", json={"name": "技能A", "instructions": "执行某任务"})
    assert r.status_code == 200, r.text
    skill = r.json()
    assert skill["id"] and skill["name"] == "技能A"

    assert client.get("/api/skills").status_code == 200
    got = client.get(f"/api/skills/{skill['id']}").json()
    assert got["instructions"] == "执行某任务"

    r = client.put(f"/api/skills/{skill['id']}", json={"name": "技能A改", "instructions": "改"})
    assert r.status_code == 200 and r.json()["name"] == "技能A改"

    assert client.delete(f"/api/skills/{skill['id']}").json()["ok"] is True


def test_skill_404(client):
    assert client.get("/api/skills/nope").status_code == 404
    assert client.put("/api/skills/nope", json={"name": "x"}).status_code == 404


def test_skill_import_missing_manifest(client, tmp_path):
    # 无 skill.json 的目录：期望 400，而不是 500
    empty = tmp_path / "pkg"
    empty.mkdir()
    r = client.post("/api/skills/import", json={"package_dir": str(empty)})
    assert r.status_code == 400, r.text


# ---- MCP server ----

def test_mcp_servers_crud(client):
    r = client.post("/api/mcp-servers", json={
        "name": "srv", "transport": "stdio", "config": {"command": "echo", "api_key": "k"},
    })
    assert r.status_code == 200, r.text
    srv = r.json()
    assert srv["id"] and srv["config"]["api_key"] == ""  # 脱敏

    assert client.get("/api/mcp-servers").status_code == 200
    assert client.get(f"/api/mcp-servers/{srv['id']}").status_code == 200
    assert client.put(f"/api/mcp-servers/{srv['id']}", json={"name": "srv2", "transport": "stdio"}).status_code == 200
    assert client.delete(f"/api/mcp-servers/{srv['id']}").json()["ok"] is True


def test_mcp_server_404(client):
    assert client.get("/api/mcp-servers/nope").status_code == 404
    assert client.put("/api/mcp-servers/nope", json={"name": "x"}).status_code == 404


# ---- 设置 ----

def test_settings_get_set(client):
    assert client.get("/api/settings").status_code == 200
    client.post("/api/settings", json={"key": "theme", "value": "dark"})
    body = client.get("/api/settings").json()
    assert body["theme"] == "dark"


# ---- 安全：skill 文件读写路径遍历 ----

def test_skill_file_path_traversal_blocked(client, tmp_path):
    """skill 文件读写不能通过 ../ 逃逸出资源包目录。"""
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")

    skill = client.post("/api/skills", json={"name": "S", "instructions": "i"}).json()
    sid = skill["id"]

    # 写越界
    r = client.post(f"/api/skills/{sid}/file", json={"path": "../escape.txt", "content": "x"})
    assert r.status_code == 400, r.text

    # 读越界（绝对路径穿越）
    r = client.get(f"/api/skills/{sid}/file", params={"path": "../../../secret.txt"})
    assert r.status_code == 400, r.text
    assert "top-secret" not in r.text
