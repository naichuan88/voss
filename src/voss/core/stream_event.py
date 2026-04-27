# -*- coding: utf-8 -*-
"""
流式输出事件模型模块
定义统一的流式输出事件类型和数据结构，确保 VOSS 和 PenTestAGENT 的一致性
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional
from enum import Enum


class StreamEventType(Enum):
    """流式输出事件类型枚举"""
    THOUGHT = "thought"           # 思考过程
    ACTION = "action"             # 工具调用
    OBSERVATION = "observation"   # 观察结果
    FINAL_ANSWER = "final_answer" # 最终答案
    ERROR = "error"               # 错误信息
    CONFIRM_REQUEST = "confirm_request"  # 确认请求
    CONFIRM_RESULT = "confirm_result"    # 确认结果


@dataclass
class StreamEvent:
    """
    流式输出事件数据类
    
    用于流式输出时传递每个事件的信息，确保 VOSS 和 PenTestAGENT 的一致性
    
    Attributes:
        event_type: 事件类型
        content: 事件内容
        tool_name: 工具名称（仅 ACTION 类型有效）
        tool_input: 工具参数（仅 ACTION 类型有效）
        risk_level: 风险等级（仅 CONFIRM_REQUEST 类型有效）
        risk_description: 风险描述（仅 CONFIRM_REQUEST 类型有效）
        is_complete: 是否为完整事件
    """
    event_type: StreamEventType
    content: str = ""
    tool_name: Optional[str] = None
    tool_input: Optional[Dict[str, Any]] = None
    risk_level: Optional[str] = None
    risk_description: Optional[str] = None
    is_complete: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "event_type": self.event_type.value,
            "content": self.content,
            "tool_name": self.tool_name,
            "tool_input": self.tool_input,
            "risk_level": self.risk_level,
            "risk_description": self.risk_description,
            "is_complete": self.is_complete
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StreamEvent":
        """从字典创建 StreamEvent"""
        return cls(
            event_type=StreamEventType(data.get("event_type", "final_answer")),
            content=data.get("content", ""),
            tool_name=data.get("tool_name"),
            tool_input=data.get("tool_input"),
            risk_level=data.get("risk_level"),
            risk_description=data.get("risk_description"),
            is_complete=data.get("is_complete", False)
        )
