"""危险指令黑名单。"""

from __future__ import annotations

import re


class DangerCommandFilter:
    """cli 危险指令黑名单：命中即拒绝执行。"""

    # 危险模式（小写匹配，覆盖常见危害操作系统的指令）
    _DANGEROUS_PATTERNS: list[str] = [
        r"\bformat\b",               # 格式化磁盘
        r"\bdiskpart\b",             # 磁盘分区管理
        r"\bdel\b[^\r\n]*\s/s",      # 递归删除文件
        r"\brmdir\b[^\r\n]*\s/s",    # 递归删除目录
        r"\brd\b[^\r\n]*\s/s",       # 递归删除目录（简写）
        r"\breg\b[^\r\n]*\sdelete",  # 删除注册表
        r"\bshutdown\b",             # 关机 / 重启
        r"\btaskkill\b[^\r\n]*\s/f", # 强制结束进程
        r"\bcipher\b[^\r\n]\s*/w",   # 磁盘擦除
        r"\brm\s+rf\s+/",            # Unix 递归删除根
        r"\bdd\s+if=.*\s+of=/dev/",  # 写设备
    ]

    def is_dangerous(self, command: str) -> bool:
        """判断命令是否命中黑名单。

        参数:
            command: 待执行的命令字符串。

        返回:
            True 表示危险，应拒绝。
        """
        cmd = command.lower()
        return any(re.search(p, cmd) for p in self._DANGEROUS_PATTERNS)
