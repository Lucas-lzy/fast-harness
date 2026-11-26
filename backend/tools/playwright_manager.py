"""Playwright 浏览器实例管理：本地浏览器探测启动、标签页、登录态持久化。"""

from __future__ import annotations

import json
from pathlib import Path


class PlaywrightManager:
    """管理一个浏览器实例（每 session 一个）。

    属性:
        _browser_name: 本地浏览器（chrome / msedge）。
        _headless: 是否无头运行。
        _storage_state_path: 登录态持久化文件路径。
    """

    def __init__(self, browser: str = "msedge", headless: bool = True, storage_state_path: str | None = None) -> None:
        """初始化管理器。

        参数:
            browser: 本地浏览器标识（chrome / msedge）。
            headless: 是否无头运行。
            storage_state_path: 登录态文件路径（保存/加载）。
        """
        self._browser_name = browser
        self._headless = headless
        self._storage_state_path = storage_state_path
        self._pw = None
        self._browser = None
        self._context = None
        self._active_index = 0

    async def start(self):
        """启动浏览器（若未启动），返回当前 page。"""
        if self._context is not None:
            return self.page
        from playwright.async_api import async_playwright

        self._pw = await async_playwright().start()
        launch_kwargs = {"headless": self._headless}
        if self._browser_name in ("chrome", "msedge"):
            self._browser = await self._pw.chromium.launch(channel=self._browser_name, **launch_kwargs)
        else:
            self._browser = await self._pw.chromium.launch(**launch_kwargs)

        storage = None
        if self._storage_state_path and Path(self._storage_state_path).exists():
            storage = str(self._storage_state_path)
        self._context = await self._browser.new_context(storage_state=storage)
        if not self._context.pages:
            await self._context.new_page()
        self._active_index = 0
        return self.page

    @property
    def pages(self):
        """当前 context 的所有页面。"""
        return self._context.pages if self._context else []

    @property
    def page(self):
        """当前激活的页面。"""
        pages = self.pages
        if not pages:
            return None
        self._active_index = min(self._active_index, len(pages) - 1)
        return pages[self._active_index]

    def switch_tab(self, index: int) -> bool:
        """切换激活标签页。"""
        if 0 <= index < len(self.pages):
            self._active_index = index
            return True
        return False

    async def new_tab(self, url: str = "about:blank"):
        """打开新标签页并激活。"""
        page = await self._context.new_page()
        if url and url != "about:blank":
            await page.goto(url)
        self._active_index = len(self.pages) - 1
        return page

    async def save_auth(self) -> str:
        """保存登录态到 storage_state 文件，返回文件路径。"""
        if self._storage_state_path is None:
            return ""
        state = await self._context.storage_state()
        path = Path(self._storage_state_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        return str(path)

    async def close(self) -> None:
        """销毁浏览器实例。"""
        if self._context is not None:
            await self._context.close()
        if self._browser is not None:
            await self._browser.close()
        if self._pw is not None:
            await self._pw.stop()
        self._context = None
        self._browser = None
        self._pw = None
