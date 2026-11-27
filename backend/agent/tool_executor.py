"""工具执行器：路径解析 + 安全校验 + 高风险确认 + 执行。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path

from backend.security.authorized_dir import AuthorizedDirGuard
from backend.security.danger_command import DangerCommandFilter
from backend.tools.registry import ToolRegistry

# 确认回调：接收 (kind, description, options)，返回用户选择的选项标识
ConfirmCallback = Callable[[str, str, list[str]], Awaitable[str]]


class ToolExecutor:
    """在 agent loop 与工具之间做安全包装。

    职责：
    - 相对路径解析到工作空间；越界路径触发确认（单次 / 永久加入授权目录 / 拒绝）。
    - cli 命令危险指令黑名单拦截。
    - 高风险工具触发确认（单次 / 会话不再询问 / 拒绝）。
    """

    # 含路径参数的工具 -> 需要解析校验的路径参数名
    _PATH_ARGS: dict[str, list[str]] = {"file": ["path", "new_path"], "directory": ["path", "new_path"]}
    # 整体高风险的工具
    _HIGH_RISK_TOOLS: set[str] = {"python", "cli"}
    # 按操作判高风险的工具
    _HIGH_RISK_OPS: dict[str, set[str]] = {"file": {"delete", "rename"}, "directory": {"delete", "rename"}}
    # 只读操作（越界时走确认；其余写操作在严格模式下直接拒绝）
    _READ_OPS: dict[str, set[str]] = {"file": {"read", "find"}}

    def __init__(
        self,
        registry: ToolRegistry,
        workspace: str,
        authorized_dirs: list[str],
        confirm: ConfirmCallback,
        persist_dir: Callable[[str], Awaitable[None]] | None = None,
        deny_write_outside: bool = False,
    ) -> None:
        """初始化执行器。

        参数:
            registry: 工具注册表。
            workspace: 工作空间（相对路径的基准）。
            authorized_dirs: 授权目录列表。
            confirm: 确认回调。
            persist_dir: 「永久允许」时把路径持久化到授权目录的回调。
            deny_write_outside: 为 True 时，写操作越界直接拒绝（不弹确认）；
                只读操作越界仍走确认。用于 skill 交互等限定在资源包内写文件的场景。
        """
        self._registry = registry
        self._workspace = Path(workspace)
        self._guard = AuthorizedDirGuard(authorized_dirs)
        self._danger = DangerCommandFilter()
        self._confirm = confirm
        self._persist_dir = persist_dir
        self._deny_write_outside = deny_write_outside
        # 会话内「不再询问」的 (tool, operation) 集合
        self._session_allowed: set[tuple[str, str]] = set()

    def _resolve(self, path: str) -> Path:
        """相对路径解析到工作空间，绝对路径原样返回。"""
        p = Path(path)
        return p if p.is_absolute() else (self._workspace / p)

    def tool_formats(self) -> list[dict]:
        """返回注册表中全部工具的 OpenAI function calling 定义。"""
        return self._registry.to_openai_format()

    async def execute(self, name: str, args: dict) -> str:
        """执行工具调用（含安全校验与确认）。

        参数:
            name: 工具名。
            args: 工具调用参数。

        返回:
            工具结果文本。
        """
        tool = self._registry.get(name)
        if tool is None:
            return f"未知工具: {name}"
        args = dict(args)
        op = args.get("operation", "")

        # 兼容部分模型遗漏必填 operation 参数：按其它参数推断默认操作（读/建为最安全默认）
        if not op:
            if name == "file":
                if args.get("content") is not None:
                    op = "write"
                elif args.get("new_path") is not None:
                    op = "rename"
                elif args.get("pattern") is not None:
                    op = "find"
                else:
                    op = "read"
            elif name == "directory":
                op = "rename" if args.get("new_path") is not None else "create"
            args["operation"] = op

        # 1. 路径解析 + 越界校验
        for key in self._PATH_ARGS.get(name, []):
            if args.get(key):
                resolved = self._resolve(args[key])
                args[key] = str(resolved)
                if not self._guard.is_allowed(str(resolved)):
                    # 只读操作（file read/find）越界走确认；写操作越界在严格模式下直接拒绝
                    is_read = op in self._READ_OPS.get(name, set())
                    if self._deny_write_outside and not is_read:
                        return f"拒绝在授权目录之外写入：{resolved}（仅允许在 skill 资源包内生成文件）"
                    # 永久允许授权「所在目录」，而非文件本身（文件夹级别）
                    folder = resolved.parent
                    choice = await self._confirm(
                        "path_outside",
                        f"访问授权目录之外的路径：{resolved}\n（永久允许将授权其所在目录：{folder}）",
                        ["allow_once", "allow_permanent", "deny"],
                    )
                    if choice == "deny":
                        return f"用户拒绝访问 {resolved}"
                    if choice == "allow_permanent":
                        self._guard.add_dir(str(folder))
                        if self._persist_dir is not None:
                            await self._persist_dir(str(folder))

        # 2. cli 危险指令拦截
        if name == "cli" and self._danger.is_dangerous(args.get("command", "")):
            return "危险指令已拦截，不予执行"

        # 3. 高风险确认
        high_risk = (
            name in self._HIGH_RISK_TOOLS
            or op in self._HIGH_RISK_OPS.get(name, set())
            or tool.is_high_risk
        )
        if high_risk and (name, op) not in self._session_allowed:
            choice = await self._confirm(
                "high_risk",
                f"即将执行高风险操作：{name} {args}",
                ["allow_once", "allow_session", "deny"],
            )
            if choice == "deny":
                return "用户拒绝执行"
            if choice == "allow_session":
                self._session_allowed.add((name, op))

        # 4. 执行
        return await tool.execute(**args)
