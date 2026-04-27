# -*- coding: utf-8 -*-
"""
工具执行系统测试
"""

import pytest
from voss.core.tool_system import ToolExecutionSystem, tool_execution_system


class TestToolSystem:
    """
    工具执行系统测试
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
    
    def test_create_tool_context(self):
        """
        测试创建工具执行上下文
        """
        session_id = "test_session"
        asset_scope = {"example.com", "test.com"}
        allowed_roots = {"D:\\test", "E:\\data"}
        confirm_policy = "manual"
        
        tool_context = tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope,
            allowed_roots=allowed_roots,
            confirm_policy=confirm_policy
        )
        
        assert tool_context.session_id == session_id
        assert tool_context.asset_scope == asset_scope
        assert tool_context.allowed_roots == allowed_roots
        assert tool_context.confirm_policy == confirm_policy
        assert not tool_context.is_authorized
        assert len(tool_context.tool_history) == 0
        assert tool_context.current_tool is None
    
    def test_get_tool_context(self):
        """
        测试获取工具执行上下文
        """
        session_id = "test_session"
        asset_scope = {"example.com"}
        
        # 创建工具上下文
        tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope
        )
        
        # 获取工具上下文
        tool_context = tool_execution_system.get_tool_context(session_id)
        assert tool_context is not None
        assert tool_context.session_id == session_id
        
        # 获取不存在的工具上下文
        non_existent_context = tool_execution_system.get_tool_context("non_existent_session")
        assert non_existent_context is None
    
    def test_remove_tool_context(self):
        """
        测试移除工具执行上下文
        """
        session_id = "test_session"
        asset_scope = {"example.com"}
        
        # 创建工具上下文
        tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope
        )
        
        # 移除工具上下文
        result = tool_execution_system.remove_tool_context(session_id)
        assert result is True
        
        # 移除不存在的工具上下文
        result = tool_execution_system.remove_tool_context("non_existent_session")
        assert result is False
    
    def test_tool_whitelist(self):
        """
        测试工具白名单
        """
        # 添加工具到白名单
        tool_execution_system.add_tool_to_whitelist("nmap")
        tool_execution_system.add_tool_to_whitelist("sqlmap")
        
        # 检查工具是否在白名单中
        assert tool_execution_system.is_tool_allowed("nmap") is True
        assert tool_execution_system.is_tool_allowed("sqlmap") is True
        assert tool_execution_system.is_tool_allowed("metasploit") is False
        
        # 从白名单移除工具
        tool_execution_system.remove_tool_from_whitelist("nmap")
        assert tool_execution_system.is_tool_allowed("nmap") is False
    
    def test_execute_tool(self):
        """
        测试执行工具
        """
        session_id = "test_session"
        asset_scope = {"example.com"}
        allowed_roots = {"D:\\test"}
        
        # 创建工具上下文
        tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope,
            allowed_roots=allowed_roots
        )
        
        # 添加工具到白名单
        tool_execution_system.add_tool_to_whitelist("nmap")
        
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
        assert result["error"] == "工具未在白名单中"
        
        # 测试执行工具访问不在资产范围内的目标
        result = tool_execution_system.execute_tool(
            session_id=session_id,
            tool_name="nmap",
            params={"target": "test.com"}
        )
        assert "error" in result
        assert result["error"] == "资产不在允许范围内"
        
        # 测试执行工具访问不在允许根目录中的路径
        result = tool_execution_system.execute_tool(
            session_id=session_id,
            tool_name="nmap",
            params={"path": "E:\\test"}
        )
        assert "error" in result
        assert result["error"] == "路径不在允许的根目录中"
    
    def test_default_settings(self):
        """
        测试默认设置
        """
        # 设置默认确认策略
        tool_execution_system.set_default_confirm_policy("auto")
        
        # 设置默认允许的根目录
        default_roots = {"D:\\default"}
        tool_execution_system.set_default_allowed_roots(default_roots)
        
        # 创建工具上下文（使用默认设置）
        session_id = "test_session"
        asset_scope = {"example.com"}
        
        tool_context = tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope
        )
        
        assert tool_context.confirm_policy == "auto"
        assert tool_context.allowed_roots == default_roots
    
    def test_asset_allowed(self):
        """
        测试资产是否在允许范围内
        """
        session_id = "test_session"
        asset_scope = {"example.com", "test.com"}
        
        # 创建工具上下文
        tool_context = tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope
        )
        
        assert tool_context.is_asset_allowed("example.com") is True
        assert tool_context.is_asset_allowed("test.com") is True
        assert tool_context.is_asset_allowed("other.com") is False
    
    def test_path_allowed(self):
        """
        测试路径是否在允许的根目录中
        """
        session_id = "test_session"
        asset_scope = {"example.com"}
        allowed_roots = {"D:\\test", "E:\\data"}
        
        # 创建工具上下文
        tool_context = tool_execution_system.create_tool_context(
            session_id=session_id,
            asset_scope=asset_scope,
            allowed_roots=allowed_roots
        )
        
        assert tool_context.is_path_allowed("D:\\test\\file.txt") is True
        assert tool_context.is_path_allowed("E:\\data\\folder") is True
        assert tool_context.is_path_allowed("D:\\test2\\secret.txt") is False
        assert tool_context.is_path_allowed("F:\\other\\file.txt") is False

    def test_url_allowed_for_authorized_domain_and_subdomains(self):
        tool_context = tool_execution_system.create_tool_context(
            session_id="url_session",
            asset_scope={"example.com"},
        )

        assert tool_context.is_url_allowed("https://example.com/") is True
        assert tool_context.is_url_allowed("https://www.example.com/a") is True
        assert tool_context.is_url_allowed("https://deep.www.example.com/a") is True
        assert tool_context.is_url_allowed("https://notexample.com/") is False
        assert tool_context.is_url_allowed("ftp://example.com/") is False

    def test_execute_tool_denies_url_outside_asset_scope(self):
        tool_execution_system.create_tool_context(
            session_id="url_execute",
            asset_scope={"example.com"},
        )
        tool_execution_system.add_tool_to_whitelist("web_fetch")

        result = tool_execution_system.execute_tool(
            session_id="url_execute",
            tool_name="web_fetch",
            params={"url": "https://other.com/"},
        )

        assert result["error"] == "URL 不在允许资产范围内"

    def test_apply_config_sets_default_policy(self):
        tool_execution_system.apply_config(
            confirm_policy="deny",
            allowed_roots=["D:\\allowed"],
            whitelist=["nmap"],
        )
        tool_context = tool_execution_system.create_tool_context(
            session_id="configured",
            asset_scope={"example.com"},
        )

        assert tool_context.confirm_policy == "deny"
        assert tool_context.allowed_roots == {"D:\\allowed"}
        assert tool_execution_system.is_tool_allowed("nmap") is True
