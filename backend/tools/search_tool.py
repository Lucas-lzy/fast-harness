"""网络搜索工具：直接抓取 Bing 搜索结果页并解析（标题/链接/摘要）。"""

from __future__ import annotations

import asyncio
import base64
from urllib.parse import parse_qs, unquote, urlparse, quote_plus

import requests
from bs4 import BeautifulSoup

from backend.tools.base import Tool


class SearchTool(Tool):
    """网络搜索（Bing）：返回结果列表（标题、链接、摘要）。"""

    name = "search"
    description = "网络搜索：用 Bing 搜索，返回结果列表（标题、链接、摘要）。"
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "搜索关键词"},
        },
        "required": ["query"],
    }

    _HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
        )
    }

    async def execute(self, query: str) -> str:
        """搜索并返回格式化结果（阻塞的 HTTP 请求放线程池）。"""
        return await asyncio.to_thread(self._search, query)

    def _search(self, query: str, limit: int = 10) -> str:
        """抓取 Bing 结果页并解析前 limit 条结果。"""
        url = f"https://www.bing.com/search?q={quote_plus(query)}"
        resp = requests.get(url, headers=self._HEADERS, timeout=15)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        items = []
        for li in soup.select("li.b_algo"):
            a = li.select_one("h2 a")
            if a is None or not a.get("href"):
                continue
            p = li.select_one("p")
            items.append({
                "title": a.get_text(strip=True),
                "url": self._real_url(a["href"]),
                "snippet": p.get_text(strip=True) if p else "",
            })
            if len(items) >= limit:
                break

        if not items:
            return "（未找到搜索结果）"
        lines = []
        for i, it in enumerate(items, 1):
            lines.append(f"{i}. {it['title']}\n   {it['url']}\n   {it['snippet']}")
        return "\n\n".join(lines)

    @staticmethod
    def _real_url(href: str) -> str:
        """把 Bing 重定向链接还原为真实目标 URL。"""
        if "bing.com/ck/a" not in href:
            return href
        u = parse_qs(urlparse(href).query).get("u", [""])[0]
        if not u:
            return href
        try:
            decoded = base64.b64decode(u + "==").decode("utf-8")
            return unquote(decoded)
        except Exception:  # noqa: BLE001 - 解析失败时返回原链接
            return href
