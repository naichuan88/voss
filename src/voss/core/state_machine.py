# -*- coding: utf-8 -*-
"""
VOSS 状态机模块
管理系统的状态流转，支持声明授权和正式文档授权两条路径
"""

from typing import Optional, Dict, Any
from enum import Enum


class VossState(Enum):
    """
    VOSS 系统状态枚举
    """
    UNINITIALIZED = "uninitialized"  # 未初始化
    UNAUTHORIZED = "unauthorized"    # 未授权
    DECLARED_AUTH = "declared_auth"  # 声明授权
    DOCUMENT_AUTH = "document_auth"  # 正式文档授权
    READY = "ready"                  # 准备就绪
    RUNNING = "running"              # 运行中
    COMPLETED = "completed"          # 已完成
    FAILED = "failed"                # 失败


class VossStateMachine:
    """
    VOSS 状态机
    
    管理系统状态流转，支持两条授权路径：
    1. 声明授权：用户通过命令行直接声明授权
    2. 正式文档授权：用户上传授权文件进行验证
    """
    
    def __init__(self):
        """
        初始化状态机
        """
        self._current_state = VossState.UNINITIALIZED
        self._state_history = [VossState.UNINITIALIZED]
        self._context = {}
    
    @property
    def current_state(self) -> VossState:
        """
        获取当前状态
        """
        return self._current_state
    
    @property
    def state_history(self) -> list[VossState]:
        """
        获取状态历史
        """
        return self._state_history
    
    @property
    def context(self) -> Dict[str, Any]:
        """
        获取上下文信息
        """
        return self._context
    
    def transition(self, new_state: VossState, **context) -> bool:
        """
        状态转换
        
        Args:
            new_state: 新状态
            **context: 上下文信息
            
        Returns:
            bool: 转换是否成功
        """
        # 状态转换规则
        if not self._can_transition(new_state):
            return False
        
        # 执行状态转换
        self._current_state = new_state
        self._state_history.append(new_state)
        
        # 更新上下文
        if context:
            self._context.update(context)
        
        return True
    
    def _can_transition(self, new_state: VossState) -> bool:
        """
        检查状态转换是否合法
        
        Args:
            new_state: 目标状态
            
        Returns:
            bool: 是否可以转换
        """
        # 状态转换规则
        transition_rules = {
            VossState.UNINITIALIZED: [VossState.UNAUTHORIZED],
            VossState.UNAUTHORIZED: [VossState.DECLARED_AUTH, VossState.DOCUMENT_AUTH],
            VossState.DECLARED_AUTH: [VossState.READY],
            VossState.DOCUMENT_AUTH: [VossState.READY],
            VossState.READY: [VossState.RUNNING],
            VossState.RUNNING: [VossState.COMPLETED, VossState.FAILED],
            VossState.COMPLETED: [VossState.READY],
            VossState.FAILED: [VossState.READY]
        }
        
        allowed_states = transition_rules.get(self._current_state, [])
        return new_state in allowed_states
    
    def reset(self) -> None:
        """
        重置状态机
        """
        self._current_state = VossState.UNINITIALIZED
        self._state_history = [VossState.UNINITIALIZED]
        self._context = {}
    
    def is_authorized(self) -> bool:
        """
        检查是否已授权
        
        Returns:
            bool: 是否已授权
        """
        return self._current_state in [VossState.DECLARED_AUTH, VossState.DOCUMENT_AUTH, VossState.READY, VossState.RUNNING, VossState.COMPLETED, VossState.FAILED]
    
    def is_ready(self) -> bool:
        """
        检查是否准备就绪
        
        Returns:
            bool: 是否准备就绪
        """
        return self._current_state in [VossState.READY]
