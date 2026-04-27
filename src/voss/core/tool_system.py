# -*- coding: utf-8 -*-
"""
工具执行系统模块
整合 PenTestAGENT 的工具执行系统，提供 ToolContext、allowed_roots、asset_scope、confirm_policy 等功能
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

ToolExecutor = Callable[[Dict[str, Any]], Any]


@dataclass(frozen=True)
class ToolValidationResult:
    """Result of validating a tool request against the active session policy."""

    allowed: bool
    error: Optional[str] = None


@dataclass
class ToolContext:
    """
    工具执行上下文
    用于管理工具执行的环境和参数
    """
    session_id: str  # 会话ID
    asset_scope: Set[str]  # 资产范围
    allowed_roots: Set[str]  # 允许的根目录
    confirm_policy: str  # 确认策略
    is_authorized: bool = False  # 是否已授权
    tool_history: List[Dict[str, Any]] = field(default_factory=list)  # 工具执行历史
    current_tool: Optional[str] = None  # 当前执行的工具
    
    def add_tool_execution(
        self,
        tool_name: str,
        params: Dict[str, Any],
        result: Any = None,
        error: Optional[str] = None,
    ) -> None:
        """
        添加工具执行记录
        
        Args:
            tool_name: 工具名称
            params: 工具参数
            result: 执行结果
        """
        execution_record = {
            "session_id": self.session_id,
            "tool_name": tool_name,
            "params": params,
            "result": result,
            "error": error,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        self.tool_history.append(execution_record)
        logger.info(f"工具执行记录: {tool_name} - {params}")
    
    def is_asset_allowed(self, asset: str) -> bool:
        """
        检查资产是否在允许范围内
        
        Args:
            asset: 资产地址
            
        Returns:
            bool: 是否允许访问
        """
        return asset in self.asset_scope

    def _asset_host(self, asset: str) -> str:
        value = asset.strip().lower().rstrip(".")
        parsed = urlparse(value if "://" in value else f"//{value}")
        host = parsed.hostname or value.split("/", 1)[0].split(":", 1)[0]
        return host.rstrip(".")

    def is_url_allowed(self, url: str) -> bool:
        """
        检查 URL host 是否落在授权资产或其子域内。
        """
        if not url or not self.asset_scope:
            return False

        parsed = urlparse(url)
        host = (parsed.hostname or "").strip().lower().rstrip(".")
        if not parsed.scheme or parsed.scheme.lower() not in {"http", "https"} or not host:
            return False

        for asset in self.asset_scope:
            asset_host = self._asset_host(str(asset))
            if host == asset_host or host.endswith(f".{asset_host}"):
                return True
        return False
    
    def is_path_allowed(self, path: str) -> bool:
        """
        检查路径是否在允许的根目录中
        
        Args:
            path: 文件路径
            
        Returns:
            bool: 是否允许访问
        """
        if not path or not self.allowed_roots:
            return False

        try:
            candidate = Path(path).expanduser().resolve(strict=False)
        except (OSError, RuntimeError):
            return False

        for root in self.allowed_roots:
            try:
                allowed_root = Path(root).expanduser().resolve(strict=False)
            except (OSError, RuntimeError):
                continue

            if candidate == allowed_root or allowed_root in candidate.parents:
                return True
        return False


class ToolExecutionSystem:
    """
    工具执行系统
    管理工具的执行，实现默认禁用/白名单策略，纳入 VOSS guardrail/session 审计
    """
    
    def __init__(self):
        """
        初始化工具执行系统
        """
        self._tool_contexts: Dict[str, ToolContext] = {}  # 会话ID到工具上下文的映射
        self._tool_whitelist: Set[str] = set()  # 工具白名单
        self._tool_executors: Dict[str, ToolExecutor] = {}
        self._default_confirm_policy = "auto"  # 默认确认策略
        self._default_allowed_roots: Set[str] = set()  # 默认允许的根目录
        logger.info("工具执行系统初始化完成")
    
    def create_tool_context(self, session_id: str, asset_scope: Set[str], allowed_roots: Optional[Set[str]] = None, confirm_policy: Optional[str] = None) -> ToolContext:
        """
        创建工具执行上下文
        
        Args:
            session_id: 会话ID
            asset_scope: 资产范围
            allowed_roots: 允许的根目录（可选）
            confirm_policy: 确认策略（可选）
            
        Returns:
            ToolContext: 工具执行上下文
        """
        if allowed_roots is None:
            allowed_roots = self._default_allowed_roots
        
        if confirm_policy is None:
            confirm_policy = self._default_confirm_policy
        
        tool_context = ToolContext(
            session_id=session_id,
            asset_scope=asset_scope,
            allowed_roots=allowed_roots,
            confirm_policy=confirm_policy
        )
        
        self._tool_contexts[session_id] = tool_context
        logger.info(f"为会话 {session_id} 创建工具执行上下文")
        return tool_context
    
    def get_tool_context(self, session_id: str) -> Optional[ToolContext]:
        """
        获取工具执行上下文
        
        Args:
            session_id: 会话ID
            
        Returns:
            Optional[ToolContext]: 工具执行上下文
        """
        return self._tool_contexts.get(session_id)
    
    def remove_tool_context(self, session_id: str) -> bool:
        """
        移除工具执行上下文
        
        Args:
            session_id: 会话ID
            
        Returns:
            bool: 是否成功移除
        """
        if session_id in self._tool_contexts:
            del self._tool_contexts[session_id]
            logger.info(f"移除会话 {session_id} 的工具执行上下文")
            return True
        return False
    
    def add_tool_to_whitelist(self, tool_name: str) -> None:
        """
        添加工具到白名单
        
        Args:
            tool_name: 工具名称
        """
        self._tool_whitelist.add(tool_name)
        logger.info(f"工具 {tool_name} 已添加到白名单")
    
    def remove_tool_from_whitelist(self, tool_name: str) -> None:
        """
        从白名单移除工具
        
        Args:
            tool_name: 工具名称
        """
        if tool_name in self._tool_whitelist:
            self._tool_whitelist.remove(tool_name)
            logger.info(f"工具 {tool_name} 已从白名单移除")

    def register_tool_executor(self, tool_name: str, executor: ToolExecutor) -> None:
        """
        注册真实工具执行器。

        Args:
            tool_name: 工具名称
            executor: 接收参数字典并返回执行结果的可调用对象
        """
        if not tool_name:
            raise ValueError("工具名称不能为空")
        self._tool_executors[tool_name] = executor
        logger.info(f"工具 {tool_name} 已注册执行器")

    def unregister_tool_executor(self, tool_name: str) -> None:
        """
        移除真实工具执行器。
        """
        self._tool_executors.pop(tool_name, None)
    
    def is_tool_allowed(self, tool_name: str) -> bool:
        """
        检查工具是否在白名单中
        
        Args:
            tool_name: 工具名称
            
        Returns:
            bool: 是否允许执行
        """
        return tool_name in self._tool_whitelist

    def validate_tool_request(
        self,
        session_id: str,
        tool_name: str,
        params: Dict[str, Any],
    ) -> ToolValidationResult:
        """
        校验工具请求是否满足当前会话安全策略。
        """
        tool_context = self.get_tool_context(session_id)
        if tool_context is None:
            return ToolValidationResult(False, "工具上下文不存在")

        if not self.is_tool_allowed(tool_name):
            logger.warning(f"工具 {tool_name} 不在白名单中，拒绝执行")
            return ToolValidationResult(False, "工具未在白名单中")

        target = params.get("target")
        if target is not None and not tool_context.is_asset_allowed(str(target)):
            logger.warning(f"资产 {target} 不在允许范围内，拒绝执行")
            return ToolValidationResult(False, "资产不在允许范围内")

        path = params.get("path")
        if path is not None and not tool_context.is_path_allowed(str(path)):
            logger.warning(f"路径 {path} 不在允许的根目录中，拒绝执行")
            return ToolValidationResult(False, "路径不在允许的根目录中")

        url = params.get("url")
        if url is not None and not tool_context.is_url_allowed(str(url)):
            logger.warning(f"URL {url} 不在允许资产范围内，拒绝执行")
            return ToolValidationResult(False, "URL 不在允许资产范围内")

        if tool_context.confirm_policy == "deny":
            return ToolValidationResult(False, "当前确认策略拒绝工具执行")

        return ToolValidationResult(True)
    
    def execute_tool(self, session_id: str, tool_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行工具
        
        Args:
            session_id: 会话ID
            tool_name: 工具名称
            params: 工具参数
            
        Returns:
            Dict[str, Any]: 执行结果
        """
        tool_context = self.get_tool_context(session_id)
        if not tool_context:
            return {"error": "工具上下文不存在"}

        validation = self.validate_tool_request(session_id, tool_name, params)
        if not validation.allowed:
            tool_context.add_tool_execution(tool_name, params, error=validation.error)
            return {"error": validation.error}

        logger.info(f"执行工具 {tool_name}，参数: {params}")
        executor = self._tool_executors.get(tool_name)

        try:
            if executor is None:
                output: Any = f"工具 {tool_name} 执行成功"
            else:
                output = executor(params)
            result = {"success": True, "output": output}
            tool_context.add_tool_execution(tool_name, params, result=result)
            return result
        except Exception as exc:
            error = f"工具执行失败: {exc}"
            logger.exception("工具执行失败: %s", tool_name)
            tool_context.add_tool_execution(tool_name, params, error=error)
            return {"error": error}
    
    def set_default_confirm_policy(self, policy: str) -> None:
        """
        设置默认确认策略
        
        Args:
            policy: 确认策略
        """
        self._default_confirm_policy = policy
        logger.info(f"默认确认策略已设置为: {policy}")
    
    def set_default_allowed_roots(self, roots: Set[str]) -> None:
        """
        设置默认允许的根目录
        
        Args:
            roots: 允许的根目录集合
        """
        self._default_allowed_roots = roots
        logger.info(f"默认允许的根目录已设置为: {roots}")

    def apply_config(
        self,
        confirm_policy: str = "auto",
        allowed_roots: Optional[list[str]] = None,
        whitelist: Optional[list[str]] = None,
    ) -> None:
        """
        Apply configured default tool policy without creating a session.
        """
        self.set_default_confirm_policy(confirm_policy)
        self.set_default_allowed_roots(set(allowed_roots or []))
        self._tool_whitelist = set(whitelist or [])
        logger.info("工具系统配置已应用")
    
    def get_tool_whitelist(self) -> Set[str]:
        """
        获取工具白名单
        
        Returns:
            Set[str]: 工具白名单
        """
        return self._tool_whitelist

    def clear_registered_executors(self) -> None:
        """清空已注册工具执行器，主要用于测试隔离。"""
        self._tool_executors.clear()


# 全局工具执行系统实例
tool_execution_system = ToolExecutionSystem()
