"""浏览器操作工具：基于 Playwright 封装的工具组（18 项操作）。"""

from __future__ import annotations

import asyncio

from backend.tools.base import Tool
from backend.tools.playwright_manager import PlaywrightManager

# get_content 返回的正文最大长度（超出截断，避免上下文过大）
_MAX_CONTENT = 8000


class BrowserTool(Tool):
    """浏览器操作：打开/跳转/刷新/后退/读内容/点击/输入/按键/滚动/等待/上传/下载/截图/标签页/保存登录态。"""

    name = "browser"
    description = "浏览器操作：页面跳转、读内容、点击、输入、滚动、截图、标签页管理等。"
    parameters = {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "enum": [
                    "open", "navigate", "refresh", "back", "get_content", "click", "type",
                    "press", "scroll", "wait", "upload", "download", "screenshot",
                    "list_tabs", "new_tab", "close_tab", "switch_tab", "save_auth",
                ],
                "description": "操作类型",
            },
            "url": {"type": "string", "description": "网址（navigate/new_tab）"},
            "selector": {"type": "string", "description": "CSS 选择器（click/type/upload/download）"},
            "text": {"type": "string", "description": "输入内容（type）"},
            "key": {"type": "string", "description": "按键（press，如 Enter）"},
            "seconds": {"type": "number", "description": "等待秒数（wait）"},
            "pixels": {"type": "number", "description": "滚动像素（scroll，正数向下）"},
            "file_path": {"type": "string", "description": "文件路径（upload/screenshot/download）"},
            "tab_index": {"type": "integer", "description": "标签页索引（switch_tab/close_tab）"},
        },
        "required": ["operation"],
    }

    def __init__(self, manager: PlaywrightManager) -> None:
        """初始化工具。

        参数:
            manager: 浏览器实例管理器。
        """
        self._mgr = manager

    async def execute(self, operation: str, **kwargs) -> str:
        """执行浏览器操作。"""
        page = await self._mgr.start()

        if operation == "open":
            return f"浏览器已打开，当前页面：{page.url}"

        if operation == "navigate":
            await page.goto(kwargs.get("url", "about:blank"))
            return f"已跳转：{await page.title()} | {page.url}"

        if operation == "refresh":
            await page.reload()
            return f"已刷新：{await page.title()}"

        if operation == "back":
            await page.go_back()
            return f"已后退：{await page.title()} | {page.url}"

        if operation == "get_content":
            return await self._get_content(page)

        if operation == "click":
            await page.click(kwargs.get("selector", "body"))
            return f"已点击 {kwargs.get('selector')}"

        if operation == "type":
            await page.fill(kwargs.get("selector", "body"), kwargs.get("text", ""))
            return f"已输入文本到 {kwargs.get('selector')}"

        if operation == "press":
            await page.keyboard.press(kwargs.get("key", "Enter"))
            return f"已按下 {kwargs.get('key')}"

        if operation == "scroll":
            pixels = kwargs.get("pixels", 500)
            try:
                pixels = float(pixels)
            except (TypeError, ValueError):
                pixels = 500.0
            await page.evaluate("(p) => window.scrollBy(0, p)", pixels)
            return f"已滚动 {pixels}px"

        if operation == "wait":
            seconds = kwargs.get("seconds", 1)
            await asyncio.sleep(seconds)
            return f"已等待 {seconds}s"

        if operation == "upload":
            await page.set_input_files(kwargs.get("selector", "input[type=file]"), kwargs.get("file_path", ""))
            return f"已上传文件 {kwargs.get('file_path')}"

        if operation == "download":
            return await self._download(page, kwargs)

        if operation == "screenshot":
            path = kwargs.get("file_path", "screenshot.png")
            await page.screenshot(path=path)
            return f"已截图保存到 {path}"

        if operation == "list_tabs":
            return self._list_tabs()

        if operation == "new_tab":
            await self._mgr.new_tab(kwargs.get("url", "about:blank"))
            return f"已打开新标签页：{self._mgr.page.url}"

        if operation == "close_tab":
            idx = kwargs.get("tab_index", self._mgr.pages.index(self._mgr.page))
            pages = self._mgr.pages
            if 0 <= idx < len(pages):
                await pages[idx].close()
                return f"已关闭标签页 {idx}"
            return "标签页索引无效"

        if operation == "switch_tab":
            ok = self._mgr.switch_tab(int(kwargs.get("tab_index", 0)))
            return f"已切换标签页：{await self._mgr.page.title()}" if ok else "标签页索引无效"

        if operation == "save_auth":
            path = await self._mgr.save_auth()
            return f"已保存登录态到 {path}" if path else "未配置登录态路径"

        return f"未知操作: {operation}"

    async def _get_content(self, page) -> str:
        """返回当前页面的标题、URL 与正文文本（结构化可读信息）。"""
        title = await page.title()
        url = page.url
        try:
            body = await page.inner_text("body")
        except Exception:  # noqa: BLE001
            body = ""
        if len(body) > _MAX_CONTENT:
            body = body[:_MAX_CONTENT] + "\n...(内容已截断)"
        return f"标题：{title}\nURL：{url}\n\n{body}"

    async def _download(self, page, kwargs) -> str:
        """点击触发下载并保存到指定路径。"""
        file_path = kwargs.get("file_path", "download")
        selector = kwargs.get("selector", "body")
        async with page.expect_download() as dl_info:
            await page.click(selector)
        download = await dl_info.value
        await download.save_as(file_path)
        return f"已下载到 {file_path}"

    def _list_tabs(self) -> str:
        """列出所有标签页。"""
        lines = []
        for i, p in enumerate(self._mgr.pages):
            mark = " <- 当前" if p is self._mgr.page else ""
            lines.append(f"[{i}] {p.url}{mark}")
        return "\n".join(lines) if lines else "（无标签页）"
