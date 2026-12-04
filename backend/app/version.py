"""应用版本号：单一来源。

- 运行时：`backend/app/server.py` 从这里读 APP_VERSION（健康探针展示）。
- 打包：`build.ps1` 从这里读，注入 Inno Setup 的 AppVersion。

升级时只需改这里的 ``__version__`` 一处。
"""

__version__ = "0.1.0"
