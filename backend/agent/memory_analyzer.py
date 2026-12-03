"""后台记忆分析：每轮对话后，用 fast 模型提取值得记住的信息并追加到长期记忆，
并在超阈值时触发压缩（硬遗忘低重要性条目 + LLM 摘要）。"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timedelta, timezone

from backend.agent.llm import LLMClient
from backend.agent.model_router import ModelRouter
from backend.app.services.lead_agent_service import LeadAgentService

_SYSTEM_PROMPT = (
    "你是记忆分析器。从用户消息中提取值得长期记住的信息（偏好、事实、决策等）。"
    "只输出 JSON：{\"memory\": [\"条目1\", \"条目2\"]}。没有值得记住的就输出 {\"memory\": []}。"
    "不要输出 JSON 以外的内容。"
)

# 压缩阈值：条目数或总字符数超限则触发压缩
_MEMORY_COMPRESS_COUNT = 50
_MEMORY_COMPRESS_CHARS = 10000
# 硬遗忘：importance 低于该值且创建超过该天数的条目被物理删除
_FORGET_IMPORTANCE = 2
_FORGET_DAYS = 30

_COMPRESS_SYSTEM = (
    "你是长期记忆压缩器。给定一批长期记忆条目（JSON 数组，每条含 content 和 importance）。"
    "请压缩合并：合并相似/重复条目，删除过时、不重要、已失效的内容，保留仍然重要的信息，用简洁语言重写。"
    "只输出 JSON 数组：[{\"content\": \"...\", \"importance\": 1-10}, ...]。"
    "不要输出 JSON 以外的内容。"
)


class MemoryAnalyzer:
    """后台异步分析对话并维护长期记忆（追加 + 压缩 + 遗忘，不阻塞主对话循环）。"""

    def __init__(self, model_router: ModelRouter, lead_service: LeadAgentService) -> None:
        """初始化分析器。

        参数:
            model_router: 模型路由（用 fast 模型）。
            lead_service: lead agent 服务。
        """
        self._model_router = model_router
        self._lead_service = lead_service
        # 串行化多轮并发的记忆分析，避免「压缩读→LLM→写」与「追加写」之间的 read-modify-write 竞态
        self._lock = asyncio.Lock()

    async def analyze_and_update(self, lead_agent_id: str, user_message: str, assistant_reply: str) -> None:
        """分析一轮对话：提取并追加记忆，超阈值时压缩（失败静默）。"""
        async with self._lock:
            try:
                items = await self._analyze(user_message, assistant_reply)
                for item in items:
                    if item.strip():
                        self._lead_service.append_memory(lead_agent_id, f"- {item.strip()}")
            except Exception:  # noqa: BLE001 - 后台分析失败静默
                return
            try:
                await self._maybe_compress(lead_agent_id)
            except Exception:  # noqa: BLE001 - 压缩失败静默
                return

    async def _analyze(self, user_message: str, assistant_reply: str) -> list[str]:
        """调用 fast 模型提取记忆条目列表。"""
        base_url, api_key, model = self._model_router.resolve("fast")
        llm = LLMClient(base_url, api_key)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"用户消息：{user_message}\n助手回复：{assistant_reply}"},
        ]
        resp = await llm.chat(model, messages)
        data = self._extract_json(resp["content"])
        if isinstance(data, dict):
            return data.get("memory", [])
        return []

    async def _maybe_compress(self, lead_agent_id: str) -> None:
        """记忆超阈值时：硬遗忘低重要性久未更新条目 + LLM 摘要压缩。"""
        memory = self._lead_service.list_memory(lead_agent_id)
        if not memory:
            return
        total_chars = sum(len(m["content"]) for m in memory)
        if len(memory) < _MEMORY_COMPRESS_COUNT and total_chars < _MEMORY_COMPRESS_CHARS:
            return

        # 硬遗忘：低重要性且创建超过 _FORGET_DAYS 天的条目物理删除
        cutoff = datetime.now(timezone.utc) - timedelta(days=_FORGET_DAYS)
        kept: list[dict] = []
        for m in memory:
            try:
                created = datetime.fromisoformat(m.get("created_at", ""))
            except (ValueError, TypeError):
                kept.append(m)
                continue
            if int(m.get("importance", 5)) <= _FORGET_IMPORTANCE and created < cutoff:
                continue
            kept.append(m)

        # LLM 摘要压缩（软遗忘：合并/删除过时信息）
        compressed = await self._compress(kept)
        if compressed:
            self._lead_service.replace_memory(lead_agent_id, compressed)

    async def _compress(self, items: list[dict]) -> list[dict]:
        """调用 fast 模型把条目压缩为更少的条目列表。"""
        base_url, api_key, model = self._model_router.resolve("fast")
        llm = LLMClient(base_url, api_key)
        messages = [
            {"role": "system", "content": _COMPRESS_SYSTEM},
            {"role": "user", "content": json.dumps(items, ensure_ascii=False)},
        ]
        resp = await llm.chat(model, messages)
        data = self._extract_json(resp["content"])
        if not isinstance(data, list):
            return []
        now = datetime.now(timezone.utc).isoformat()
        result: list[dict] = []
        for d in data:
            if isinstance(d, dict) and d.get("content"):
                result.append({
                    "content": str(d["content"]).strip(),
                    "importance": int(d.get("importance", 5)),
                    "created_at": now,
                })
        return result

    @staticmethod
    def _extract_json(text: str):
        """从模型输出中稳健提取 JSON（对象或数组）。"""
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}|\[.*\]", text, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(0))
                except json.JSONDecodeError:
                    pass
        return None
