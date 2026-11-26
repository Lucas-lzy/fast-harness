"""工具层：内置工具、MCP 客户端、动态 venv、Playwright 管理。"""

from backend.tools.cli_tool import CliTool
from backend.tools.dir_tool import DirTool
from backend.tools.file_tool import FileTool
from backend.tools.python_tool import PythonTool
from backend.tools.registry import ToolRegistry
from backend.tools.venv_manager import DynamicVenvManager


def build_basic_tools(workspace: str, venv_manager: DynamicVenvManager) -> ToolRegistry:
    """构建基础工具集（file / directory / python / cli）。

    参数:
        workspace: lead agent 工作空间（cli 的执行目录）。
        venv_manager: 共享的动态 venv 管理器。

    返回:
        注册了基础工具的 ToolRegistry。
    """
    return ToolRegistry([
        FileTool(),
        DirTool(),
        PythonTool(venv_manager),
        CliTool(workspace),
    ])
