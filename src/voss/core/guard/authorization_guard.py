# -*- coding: utf-8 -*-
"""
授权守卫模块
作为路由中间件，拦截所有需要授权的指令
"""

import logging
from typing import Any, Optional, Tuple

from voss.core.models import WHITELISTED_COMMAND_TYPES
from voss.core.tool_system import tool_execution_system
from voss.utils.authorization import AuthorizationChecker

logger = logging.getLogger(__name__)


class AuthorizationGuard:
    """
    授权守卫（路由中间件）
    
    在路由分发前拦截需要授权的指令，实现全局授权机制。
    使用白名单机制：白名单外的所有指令都需要授权才能执行。
    """
    
    def __init__(self, enabled: bool = True) -> None:
        """
        初始化授权守卫
        
        Args:
            enabled: 是否启用守卫（默认True）
        """
        self._checker: Optional[AuthorizationChecker] = None
        self._enabled = enabled
    
    @property
    def is_enabled(self) -> bool:
        """
        检查守卫是否启用
        """
        return self._enabled
    
    @property
    def is_checker_set(self) -> bool:
        """
        检查是否已设置授权检查器
        """
        return self._checker is not None
    
    def set_checker(self, checker: AuthorizationChecker) -> None:
        """
        设置授权检查器
        
        Args:
            checker: 授权检查器实例
        """
        if checker is None:
            raise ValueError("授权检查器不能为None")
        
        self._checker = checker
        logger.info("已设置授权检查器")
    
    def enable(self) -> None:
        """
        启用守卫
        """
        self._enabled = True
        logger.info("授权守卫已启用")
    
    def disable(self) -> None:
        """
        禁用守卫（仅用于测试或特殊场景）
        """
        self._enabled = False
        logger.warning("授权守卫已禁用。生产环境请勿使用此功能")
    
    def check(self, command: Any) -> Tuple[bool, Optional[str]]:
        """
        检查指令是否可以执行
        
        判断逻辑：
        1. 如果守卫未启用 → 直接放行
        2. 如果指令在白名单中 → 放行
        3. 如果未设置检查器 → 拒绝非白名单指令
        4. 检查授权状态：
           - 已授权且未过期 → 放行
           - 未授权/已过期/已撤销 → 拦截并返回错误信息
        5. 对于工具调用，检查是否在工具白名单中
        
        Args:
            command: 指令对象，必须包含command_type属性
            
        Returns:
            Tuple[bool, Optional[str]]: 
                - 第一个元素：True表示允许执行，False表示拦截
                - 第二个元素：拦截时的错误信息
        """
        
        # 1. 检查守卫是否启用
        if not self._enabled:
            return (True, None)
        
        # 2. 获取指令类型
        try:
            command_type = command.command_type
        except AttributeError:
            logger.error(f"指令对象缺少command_type属性: {type(command)}")
            return (False, "无效的指令格式")
        
        # 3. 白名单检查
        if command_type in WHITELISTED_COMMAND_TYPES:
            logger.debug(f"指令 '{command_type}' 在白名单中，放行")
            return (True, None)

        # 4. 检查是否设置了检查器。未设置时默认拒绝非白名单指令。
        if self._checker is None:
            logger.error("授权守卫未设置检查器，拒绝非白名单请求")
            return (False, "授权守卫未初始化，拒绝执行")
        
        # 5. 非白名单指令，检查授权状态
        authorized, error_msg = self._checker.check_authorization_with_expiry()
        
        if not authorized:
            logger.warning(
                f"未授权用户尝试执行 '{command_type}' 指令，目标: "
                f"{getattr(command, 'target', '未知')}"
            )
            return (False, error_msg)
        
        # 6. 对于工具调用，检查是否在工具白名单中
        if command_type == "tool_call":
            try:
                tool_name = command.tool_name
                if not tool_execution_system.is_tool_allowed(tool_name):
                    logger.warning(f"工具 '{tool_name}' 不在白名单中，拒绝执行")
                    return (False, f"工具 '{tool_name}' 未在白名单中")
            except AttributeError:
                logger.error("工具调用指令缺少tool_name属性")
                return (False, "无效的工具调用格式")
        
        logger.debug(f"指令 '{command_type}' 通过授权检查")
        return (True, None)
    
    def is_whitelisted(self, command_type: str) -> bool:
        """
        检查指令类型是否在白名单中
        
        Args:
            command_type: 指令类型字符串
            
        Returns:
            bool: 在白名单返回True
        """
        return command_type in WHITELISTED_COMMAND_TYPES
    
    def get_whitelisted_commands(self) -> list[str]:
        """
        获取白名单指令列表
        
        Returns:
            白名单指令类型列表
        """
        return list(WHITELISTED_COMMAND_TYPES)
