# -*- coding: utf-8 -*-
"""
集成测试
覆盖授权流程、工具执行安全、ReAct 集成等关键功能
"""

import pytest
from typer.testing import CliRunner
from voss.core.guard.authorization_guard import AuthorizationGuard
from voss.utils.authorization import AuthorizationChecker
from voss.core.tool_system import tool_execution_system
from voss.core.llm.react_adapter import VossReActAdapter
from langchain_core.tools import BaseTool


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


class MockCommand:
    """
    模拟命令类
    """
    def __init__(self, command_type, **kwargs):
        self.command_type = command_type
        for key, value in kwargs.items():
            setattr(self, key, value)


class TestIntegration:
    """
    集成测试类
    """

    def setup_method(self):
        """
        测试前的设置
        """
        # 清除工具白名单
        tool_execution_system._tool_whitelist.clear()
        # 清除工具上下文
        tool_execution_system._tool_contexts.clear()
        # 清除注册执行器
        tool_execution_system.clear_registered_executors()
        # 清除所有授权记录
        from voss.utils.auth_store import AuthorizationStore
        store = AuthorizationStore()
        store.clear_all()

    def test_authorization_flow(self):
        """
        测试授权流程
        """
        # 创建授权检查器和守卫
        checker = AuthorizationChecker()
        guard = AuthorizationGuard()
        guard.set_checker(checker)

        # 测试未授权状态
        command = MockCommand("test_command")
        allowed, error_msg = guard.check(command)
        assert not allowed
        assert "系统未授权" in error_msg

        # 测试声明授权
        success, msg = checker.authorize_with_declaration("example.com")
        assert success
        assert "声明授权成功" in msg

        # 测试授权后可以执行命令
        allowed, error_msg = guard.check(command)
        assert allowed
        assert error_msg is None

        # 测试授权状态信息
        status_info = checker.get_authorization_status()
        assert "授权状态信息" in status_info
        assert "example.com" in status_info

        # 测试撤销授权
        success, msg = checker.revoke_authorization()
        assert success
        assert "已撤销授权" in msg

        # 测试撤销后无法执行命令
        allowed, error_msg = guard.check(command)
        assert not allowed
        assert "系统未授权" in error_msg

    def test_guard_denies_non_whitelisted_command_without_checker(self):
        """
        授权守卫未设置 checker 时，非白名单命令必须默认拒绝。
        """
        guard = AuthorizationGuard()

        allowed, error_msg = guard.check(MockCommand("status"))
        assert allowed
        assert error_msg is None

        allowed, error_msg = guard.check(MockCommand("test_command"))
        assert not allowed
        assert "授权守卫未初始化" in error_msg

    def test_cli_hader_unauthorized_is_console_safe(self):
        """
        未授权 CLI 输出不能包含 Windows GBK 无法编码的符号。
        """
        from voss.cli import app, auth_checker

        auth_checker.store.clear_all()
        result = CliRunner().invoke(app, ["hader", "--once", "--request", "test"])

        assert result.exit_code == 0
        assert "系统未授权" in result.output
        result.output.encode("gbk")
        assert "⚠" not in result.output

    def test_cli_hader_request_enters_interactive_session(self, monkeypatch):
        """
        hader --request 应将请求作为首轮输入，并保持交互会话语义。
        """
        from voss.cli import app

        calls = []

        class FakeSession:
            def run(self, initial_request=None):
                calls.append(("run", initial_request))

            def run_once(self, request):
                calls.append(("run_once", request))
                return ""

        monkeypatch.setattr("voss.cli._create_hader_session", lambda: FakeSession())
        result = CliRunner().invoke(app, ["hader", "--request", "hello"])

        assert result.exit_code == 0
        assert calls == [("run", "hello")]

    def test_cli_hader_once_uses_single_turn_mode(self, monkeypatch):
        """
        hader --once 应保留脚本友好的一次性调用语义。
        """
        from voss.cli import app

        calls = []

        class FakeSession:
            def run(self, initial_request=None):
                calls.append(("run", initial_request))

            def run_once(self, request):
                calls.append(("run_once", request))
                return "ok"

        monkeypatch.setattr("voss.cli._create_hader_session", lambda: FakeSession())
        result = CliRunner().invoke(app, ["hader", "--once", "--request", "hello"])

        assert result.exit_code == 0
        assert calls == [("run_once", "hello")]

    def test_cli_hader_session_includes_builtin_web_tools(self):
        from voss.cli import _create_hader_session

        session = _create_hader_session()
        tool_names = {tool.name for tool in session.adapter.get_tools()}

        assert {"web_search", "web_fetch"}.issubset(tool_names)

    def test_cli_root_enters_interactive_session(self, monkeypatch):
        """
        voss 无子命令时默认进入 hader 交互模式。
        """
        from voss.cli import app

        calls = []

        class FakeSession:
            def run(self, initial_request=None):
                calls.append(("run", initial_request))

            def run_once(self, request):
                calls.append(("run_once", request))
                return ""

        monkeypatch.setattr("voss.cli._create_hader_session", lambda: FakeSession())
        result = CliRunner().invoke(app, [])

        assert result.exit_code == 0
        assert calls == [("run", None)]

    def test_tool_execution_security(self):
        """
        测试工具执行安全
        """
        # 创建工具执行上下文
        session_id = "test_session"
        asset_scope = {"example.com", "test.com"}
        allowed_roots = {"D:\\test", "E:\\data"}

        tool_context = tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope,
            allowed_roots=allowed_roots
        )

        # 测试工具白名单
        assert not tool_execution_system.is_tool_allowed("nmap")
        tool_execution_system.add_tool_to_whitelist("nmap")
        assert tool_execution_system.is_tool_allowed("nmap")

        # 测试执行白名单中的工具
        result = tool_execution_system.execute_tool(
            session_id=session_id,
            tool_name="nmap",
            params={"target": "example.com"}
        )
        assert result["success"] is True

        # 测试执行不在白名单中的工具
        result = tool_execution_system.execute_tool(
            session_id=session_id,
            tool_name="sqlmap",
            params={"target": "example.com"}
        )
        assert "error" in result
        assert "工具未在白名单中" in result["error"]

        # 测试执行工具访问不在资产范围内的目标
        result = tool_execution_system.execute_tool(
            session_id=session_id,
            tool_name="nmap",
            params={"target": "other.com"}
        )
        assert "error" in result
        assert "资产不在允许范围内" in result["error"]

        # 测试执行工具访问不在允许根目录中的路径
        result = tool_execution_system.execute_tool(
            session_id=session_id,
            tool_name="nmap",
            params={"path": "F:\\other"}
        )
        assert "error" in result
        assert "路径不在允许的根目录中" in result["error"]

    def test_react_integration(self):
        """
        测试 ReAct 集成
        """
        # 创建 ReAct 适配器
        adapter = VossReActAdapter()

        # 添加测试工具
        test_tool = DummyTool()
        adapter.add_tool(test_tool)

        # 测试工具添加和获取
        tools = adapter.get_tools()
        assert len(tools) == 1
        assert tools[0].name == "test_tool"

        # 测试工具上下文管理
        adapter.update_tool_context({"key1": "value1"})
        adapter.update_tool_context({"key2": "value2"})
        adapter.clear_tool_context()

        # 测试审计日志
        adapter._log_audit("test_event", "测试消息", {"key": "value"})
        logs = adapter.get_audit_logs()
        assert len(logs) == 1
        assert logs[0]["event_type"] == "test_event"
        assert logs[0]["message"] == "测试消息"
        assert logs[0]["metadata"]["key"] == "value"
        adapter.clear_audit_logs()

        # 测试事件转换
        voss_event = {"type": "human", "content": "测试消息"}
        langchain_message = adapter._convert_to_langchain_message(voss_event)
        assert langchain_message.content == "测试消息"

        converted_event = adapter._convert_from_langchain_message(langchain_message)
        assert converted_event["type"] == "human"
        assert converted_event["content"] == "测试消息"

    def test_authorization_guard_with_tool_call(self):
        """
        测试授权守卫对工具调用的拦截
        """
        # 创建授权检查器和守卫
        checker = AuthorizationChecker()
        guard = AuthorizationGuard()
        guard.set_checker(checker)

        # 添加工具到白名单
        tool_execution_system.add_tool_to_whitelist("nmap")

        # 测试未授权时工具调用被拦截
        tool_command = MockCommand("tool_call", tool_name="nmap")
        allowed, error_msg = guard.check(tool_command)
        assert not allowed
        assert "系统未授权" in error_msg

        # 授权后测试
        checker.authorize_with_declaration("example.com")

        # 测试白名单中的工具可以执行
        allowed, error_msg = guard.check(tool_command)
        assert allowed
        assert error_msg is None

        # 测试不在白名单中的工具被拦截
        tool_command.tool_name = "sqlmap"
        allowed, error_msg = guard.check(tool_command)
        assert not allowed
        assert "未在白名单中" in error_msg

    def test_complete_integration_flow(self):
        """
        测试完整的集成流程
        """
        # 1. 初始化组件
        checker = AuthorizationChecker()
        guard = AuthorizationGuard()
        guard.set_checker(checker)
        adapter = VossReActAdapter()

        # 2. 测试未授权状态
        command = MockCommand("test_command")
        allowed, error_msg = guard.check(command)
        assert not allowed

        # 3. 执行授权
        success, msg = checker.authorize_with_declaration("example.com")
        assert success

        # 4. 授权后可以执行命令
        allowed, error_msg = guard.check(command)
        assert allowed

        # 5. 配置工具执行系统
        session_id = "test_session"
        asset_scope = {"example.com"}
        allowed_roots = {"D:\\test"}

        tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope,
            allowed_roots=allowed_roots
        )

        # 6. 添加工具到白名单
        tool_execution_system.add_tool_to_whitelist("nmap")

        # 7. 执行工具
        result = tool_execution_system.execute_tool(
            session_id=session_id,
            tool_name="nmap",
            params={"target": "example.com"}
        )
        assert result["success"] is True

        # 8. 测试 ReAct 适配器
        test_tool = DummyTool()
        adapter.add_tool(test_tool)

        # 9. 清理
        checker.revoke_authorization()
        tool_execution_system.remove_tool_context(session_id)
        tool_execution_system.remove_tool_from_whitelist("nmap")
