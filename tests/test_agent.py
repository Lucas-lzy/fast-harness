"""Agent 层单元测试：上下文装配、sub agent 工厂、agent loop 并行委派。"""

from __future__ import annotations

import asyncio
import time

import backend.agent.agent_loop as agent_loop_mod
from backend.agent.agent_loop import AgentLoop
from backend.agent.context import ContextAssembler
from backend.agent.sub_agent import SubAgentFactory
from backend.models.lead_agent import LeadAgent


def test_context_lead_and_sub():
    a = LeadAgent(name="x", agent_md="你是助手", soul_md="角色：客服",
                  workspace="C:/ws", authorized_dirs=["C:/ws"])
    lead = ContextAssembler.build_lead_system(a)
    assert "你是助手" in lead and "客服" in lead and "C:/ws" in lead
    assert "委派" in lead and "sub agent" in lead  # 能力说明
    sub = ContextAssembler.build_sub_system("code", "C:/ws", ["C:/ws"])
    assert "编码" in sub and "C:/ws" in sub


def test_sub_agent_stub():
    async def confirm(kind, desc, opts, detail=None):
        return "deny"

    async def persist(p):
        pass

    f = SubAgentFactory(None, None, confirm, persist)
    stub = f.create("skill", "C:/ws", ["C:/ws"])  # skill 仍未实现
    assert "尚未实现" in asyncio.run(stub.run("test"))
    sub = f.create("general", "C:/ws", ["C:/ws"])
    assert sub.__class__.__name__ == "SubAgent"
    bsub = f.create("browser", "C:/ws", ["C:/ws"])
    assert bsub.__class__.__name__ == "BrowserSubAgent"


def test_agent_loop_parallel_delegate():
    """两个 delegate 工具调用应并行执行，结果按原顺序追加。"""

    class MockExecutor:
        def __init__(self):
            self.calls = []

        def tool_formats(self):
            return []

        async def execute(self, name, args):
            self.calls.append((name, args.get("task")))
            await asyncio.sleep(0.05)
            return f"result-{args.get('task')}"

    async def run():
        ex = MockExecutor()
        loop = AgentLoop.__new__(AgentLoop)
        loop._executor = ex
        tool_calls = [
            {"id": "1", "type": "function", "function": {"name": "delegate", "arguments": '{"sub_agent":"code","task":"A"}'}},
            {"id": "2", "type": "function", "function": {"name": "delegate", "arguments": '{"sub_agent":"code","task":"B"}'}},
        ]
        conv = []
        start = time.monotonic()
        await loop._execute_tool_calls(tool_calls, conv, 1, {}, None)
        elapsed = time.monotonic() - start
        assert len(ex.calls) == 2
        assert elapsed < 0.09, f"两个 delegate 应并行（耗时 {elapsed:.3f}s）"
        assert [m["content"] for m in conv] == ["result-A", "result-B"]
        assert [m["tool_call_id"] for m in conv] == ["1", "2"]

    asyncio.run(run())


def test_agent_loop_max_rounds(monkeypatch):
    """LLM 持续返回工具调用时，达到 max_rounds 应中止，而不是无限循环。"""

    class FakeLLM:
        def __init__(self, base_url, api_key):
            pass

        async def chat(self, model, messages, tools=None, on_token=None):
            return {
                "content": "",
                "tool_calls": [{"id": "1", "type": "function", "function": {"name": "python", "arguments": "{}"}}],
            }

    monkeypatch.setattr(agent_loop_mod, "LLMClient", FakeLLM)

    class FakeRouter:
        def resolve(self, tier):
            return ("http://x", "k", "m")

    class FakeExecutor:
        def tool_formats(self):
            return []

        async def execute(self, name, args):
            return "ok"

    async def run():
        loop = AgentLoop(FakeRouter(), FakeExecutor(), max_rounds=3)
        conv = []
        parts = []
        async def on_token(t):
            parts.append(t)
        await loop.run("sys", conv, on_token)
        return conv, "".join(parts)

    conv, text = asyncio.run(run())
    # 3 轮：每轮 1 条 assistant + 1 条 tool = 6 条
    assert len(conv) == 6
    assert "最大执行轮次" in text
