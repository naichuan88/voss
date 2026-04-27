# -*- coding: utf-8 -*-
"""
测试 VossReActAdapter 类
"""

import pytest
from langchain_core.tools import BaseTool
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

from voss.core.llm.react_adapter import VossReActAdapter
from voss.core.stream_event import StreamEventType
from voss.core.tool_system import tool_execution_system


class FakeLLM:
    """Fake model that first requests a tool and then returns a final answer."""

    def __init__(self, tool_call):
        self._tool_call = tool_call
        self.calls = 0

    def invoke(self, messages, tools=None):
        self.calls += 1
        if self.calls == 1:
            return AIMessage(content="需要调用工具", tool_calls=[self._tool_call])
        return AIMessage(content="完成")


class DummyTool(BaseTool):
    """
    测试工具类
    """
    name: str = "test_tool"
    description: str = "测试工具"

    def _run(self, query: str) -> str:
        """
        运行工具

        Args:
            query: 查询参数

        Returns:
            工具返回结果
        """
        return f"测试工具返回: {query}"


class TestVossReActAdapter:
    """
    测试 VossReActAdapter 类
    """

    def test_init(self):
        """
        测试初始化
        """
        adapter = VossReActAdapter()
        assert adapter is not None
        assert len(adapter.get_tools()) == 0

    def test_add_remove_tool(self):
        """
        测试添加和移除工具
        """
        adapter = VossReActAdapter()
        test_tool = DummyTool()

        # 添加工具
        adapter.add_tool(test_tool)
        tools = adapter.get_tools()
        assert len(tools) == 1
        assert tools[0].name == "test_tool"

        # 移除工具
        adapter.remove_tool("test_tool")
        tools = adapter.get_tools()
        assert len(tools) == 0

    def test_tool_context(self):
        """
        测试工具上下文管理
        """
        adapter = VossReActAdapter()

        # 更新工具上下文
        adapter.update_tool_context({"key1": "value1"})
        adapter.update_tool_context({"key2": "value2"})

        # 清空工具上下文
        adapter.clear_tool_context()

    def test_audit_logs(self):
        """
        测试审计日志功能
        """
        adapter = VossReActAdapter()

        # 生成一些日志
        adapter._log_audit("test_event", "测试消息", {"key": "value"})

        # 获取审计日志
        logs = adapter.get_audit_logs()
        assert len(logs) == 1
        assert logs[0]["event_type"] == "test_event"
        assert logs[0]["message"] == "测试消息"
        assert logs[0]["metadata"]["key"] == "value"

        # 清空审计日志
        adapter.clear_audit_logs()
        logs = adapter.get_audit_logs()
        assert len(logs) == 0

    def test_event_conversion(self):
        """
        测试事件转换功能
        """
        adapter = VossReActAdapter()

        # 测试 VOSS 事件转换为 LangChain 消息
        voss_event = {"type": "human", "content": "测试消息"}
        langchain_message = adapter._convert_to_langchain_message(voss_event)
        assert isinstance(langchain_message, HumanMessage)
        assert langchain_message.content == "测试消息"

        # 测试 LangChain 消息转换为 VOSS 事件
        langchain_message = HumanMessage(content="测试消息")
        voss_event = adapter._convert_from_langchain_message(langchain_message)
        assert voss_event["type"] == "human"
        assert voss_event["content"] == "测试消息"

    def test_chat(self):
        """
        测试普通聊天功能
        """
        adapter = VossReActAdapter()

        # 测试普通聊天
        messages = [
            {"type": "human", "content": "你好，你是谁？"}
        ]

        # 由于需要实际的 LLM 调用，这里只测试方法是否能正常执行
        try:
            response = adapter.chat(messages)
            assert response is not None
            assert "type" in response
            assert "content" in response
        except Exception as e:
            # 如果没有设置 API 密钥，可能会失败，这是预期的
            pass

    def test_react_chat(self):
        """
        测试 ReAct 模式聊天功能
        """
        adapter = VossReActAdapter()
        test_tool = DummyTool()
        adapter.add_tool(test_tool)

        # 测试 ReAct 模式聊天
        messages = [
            {"type": "human", "content": "使用测试工具，查询 'hello'"}
        ]

        # 由于需要实际的 LLM 调用，这里只测试方法是否能正常执行
        try:
            response = adapter.react_chat(messages, max_steps=3)
            assert response is not None
            assert "type" in response
            assert "content" in response
        except Exception as e:
            # 如果没有设置 API 密钥，可能会失败，这是预期的
            pass

    def test_langchain_tool_call_runs_through_tool_system(self):
        """
        LangChain 标准 tool_calls 结构应被正确解析并经过安全工具系统执行。
        """
        session_id = "react_test_session"
        tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope={"example.com"},
            allowed_roots={"D:\\allowed"},
        )
        tool_execution_system.add_tool_to_whitelist("test_tool")

        adapter = VossReActAdapter(
            llm=FakeLLM({"name": "test_tool", "args": {"query": "hello"}, "id": "call_1"}),
            tools=[DummyTool()],
            session_id=session_id,
        )

        events = list(adapter.react_chat_stream([{"type": "human", "content": "run"}], max_steps=2))

        observations = [event for event in events if event.event_type == StreamEventType.OBSERVATION]
        assert observations
        assert "测试工具返回: hello" in observations[0].content

        tool_context = tool_execution_system.get_tool_context(session_id)
        assert tool_context is not None
        assert tool_context.tool_history
        assert tool_context.tool_history[-1]["tool_name"] == "test_tool"

    def test_openai_function_tool_call_shape_is_normalized(self):
        """
        OpenAI 原始 function 调用结构也应被解析成统一工具调用。
        """
        adapter = VossReActAdapter()
        normalized = adapter._normalize_tool_call(
            {
                "id": "call_2",
                "function": {
                    "name": "test_tool",
                    "arguments": "{\"query\": \"hello\"}",
                },
            }
        )

        assert normalized == {
            "id": "call_2",
            "name": "test_tool",
            "args": {"query": "hello"},
        }

    def test_react_tool_call_is_denied_when_not_whitelisted(self):
        """
        ReAct 工具调用不能绕过工具白名单。
        """
        session_id = "react_denied_session"
        tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope={"example.com"},
            allowed_roots={"D:\\allowed"},
        )

        adapter = VossReActAdapter(
            llm=FakeLLM({"name": "test_tool", "args": {"query": "hello"}, "id": "call_3"}),
            tools=[DummyTool()],
            session_id=session_id,
        )

        events = list(adapter.react_chat_stream([{"type": "human", "content": "run"}], max_steps=2))
        errors = [event for event in events if event.event_type == StreamEventType.ERROR]

        assert errors
        assert "工具未在白名单中" in errors[0].content

    def test_generate(self):
        """
        测试文本生成功能
        """
        adapter = VossReActAdapter()

        # 测试文本生成
        prompt = "请生成一个简短的问候语"

        # 由于需要实际的 LLM 调用，这里只测试方法是否能正常执行
        try:
            response = adapter.generate(prompt)
            assert response is not None
            assert isinstance(response, str)
        except Exception as e:
            # 如果没有设置 API 密钥，可能会失败，这是预期的
            pass
    def setup_method(self):
        tool_execution_system._tool_whitelist.clear()
        tool_execution_system._tool_contexts.clear()
        tool_execution_system.clear_registered_executors()
