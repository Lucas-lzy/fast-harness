"""fast-harness 后端包。

分层结构：
- app/       应用服务层（FastAPI 路由、各业务服务）
- agent/     Agent 运行时（lead agent、sub agent、委派、模型路由）
- tools/     工具层（内置工具、MCP 客户端、动态 venv、Playwright）
- infra/     基础设施层（存储、子进程执行、后台任务）
- security/  安全层（授权目录、危险指令黑名单、确认流程）
- models/    数据模型
"""
