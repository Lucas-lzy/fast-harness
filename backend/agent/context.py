"""上下文装配：构建 lead / sub agent 的系统提示词。"""

from __future__ import annotations

from backend.models.lead_agent import LeadAgent

# lead 的能力说明（注入系统提示词，告知其可委派/规划/反问）
_LEAD_CAPABILITIES = (
    "你具备以下能力：\n"
    "- 规划（plan）：遇到复杂长任务时，可拆解为多个小任务。\n"
    "- 委派：用 delegate 工具把子任务交给合适的 sub agent 并行执行，并汇总结果。\n"
    "  可用 sub agent：code（编码任务）、general（通用任务）。\n"
    "- 反问：用 ask 工具向用户澄清疑问（给出选项与推荐）。\n"
    "- 文件读写：读文件、写文件（含 word/pdf/excel/ppt 文档）都用 file 工具，不要用 python 代码直接读写文件。"
)

# sub agent 类型 -> 角色定位描述
_SUB_ROLES: dict[str, str] = {
    "code": "你是编码 agent，负责用 python / cli / file / directory 工具完成编码类任务。",
    "general": "你是通用 agent，负责处理各种不专属于其它 agent 的通用任务。",
    "skill": "你是 skill agent，负责执行命中的 skill 任务。",
    "browser": "你是浏览器 agent，负责操作浏览器完成网页任务。",
    "loop": "你是 loop agent，负责大量循环重复的任务。",
}


class ContextAssembler:
    """构建各类 agent 的系统提示词（含工作空间与授权目录）。"""

    @staticmethod
    def build_lead_system(agent: LeadAgent, skills: list | None = None) -> str:
        """构建 lead agent 系统提示词：AGENT.md + SOUL.md + 能力 + skill + 画像/记忆 + 环境。

        参数:
            agent: lead agent（含 agent_md/soul_md/profile_md/memory_md 文件内容）。
            skills: 可用 skill 的元数据列表 [{name, description}]（供命中判断）。
        """
        parts: list[str] = []
        if agent.agent_md.strip():
            parts.append(agent.agent_md.strip())
        if agent.soul_md.strip():
            parts.append(agent.soul_md.strip())
        parts.append(_LEAD_CAPABILITIES)
        if skills:
            lines = ["可用 skill："]
            for s in skills:
                lines.append(f"- {s['name']}：{s['description']}")
            parts.append("\n".join(lines))
        if agent.profile_md.strip():
            parts.append(f"用户画像：\n{agent.profile_md.strip()}")
        if agent.memory_md.strip():
            parts.append(f"长期记忆：\n{agent.memory_md.strip()}")
        parts.append(ContextAssembler._env_block(agent.workspace, agent.authorized_dirs))
        return "\n\n".join(parts)

    @staticmethod
    def build_sub_system(agent_type: str, workspace: str, authorized_dirs: list[str]) -> str:
        """构建 sub agent 系统提示词：角色定位 + 工作空间 + 授权目录。"""
        role = _SUB_ROLES.get(agent_type, "你是 sub agent，负责完成委派给你的任务。")
        return "\n\n".join([role, ContextAssembler._env_block(workspace, authorized_dirs)])

    @staticmethod
    def _env_block(workspace: str, authorized_dirs: list[str]) -> str:
        """环境信息块：工作空间 + 授权目录。"""
        lines = [f"工作空间：{workspace}"]
        if authorized_dirs:
            lines.append("授权目录：" + "；".join(authorized_dirs))
        return "\n".join(lines)
