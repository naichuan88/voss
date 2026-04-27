# -*- coding: utf-8 -*-
"""
VOSS 核心模型模块
定义系统的核心数据结构
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

from .stream_event import StreamEventType, StreamEvent


class AuthorizationStatus(Enum):
    """
    授权状态枚举
    """
    ACTIVE = "active"      # 活跃
    EXPIRED = "expired"    # 过期
    REVOKED = "revoked"    # 撤销


__all__ = [
    "AuthorizationStatus",
    "StreamEventType",
    "StreamEvent"
]


@dataclass
class AuthorizationDocument:
    """
    授权文档模型
    """
    auth_id: str            # 授权ID
    target: str             # 目标地址
    authorized_at: datetime  # 授权时间
    expires_at: datetime     # 过期时间
    status: AuthorizationStatus  # 授权状态
    document_path: Optional[str] = None  # 授权文件路径（正式文档授权时使用）
    document_hash: Optional[str] = None  # 文件哈希值
    is_declared: bool = False  # 是否为声明授权
    
    @property
    def is_valid(self) -> bool:
        """
        检查授权是否有效
        
        Returns:
            bool: 授权是否有效
        """
        return (
            self.status == AuthorizationStatus.ACTIVE and
            datetime.now() <= self.expires_at
        )
    
    @property
    def days_remaining(self) -> int:
        """
        计算剩余天数
        
        Returns:
            int: 剩余天数
        """
        delta = self.expires_at - datetime.now()
        return max(0, delta.days)
    
    def to_dict(self) -> dict:
        """
        转换为字典
        
        Returns:
            dict: 字典表示
        """
        return {
            "auth_id": self.auth_id,
            "target": self.target,
            "document_path": self.document_path,
            "document_hash": self.document_hash,
            "authorized_at": self.authorized_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "status": self.status.value,
            "is_declared": self.is_declared
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'AuthorizationDocument':
        """
        从字典创建实例
        
        Args:
            data: 字典数据
            
        Returns:
            AuthorizationDocument: 实例
        """
        return cls(
            auth_id=data["auth_id"],
            target=data["target"],
            document_path=data.get("document_path"),
            document_hash=data.get("document_hash"),
            authorized_at=datetime.fromisoformat(data["authorized_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            status=AuthorizationStatus(data["status"]),
            is_declared=data.get("is_declared", False)
        )


# 白名单指令类型
WHITELISTED_COMMAND_TYPES = {
    "help",
    "exit",
    "auth",
    "status"
}
