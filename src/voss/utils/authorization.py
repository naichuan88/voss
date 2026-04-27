# -*- coding: utf-8 -*-
"""
授权检查模块
确保所有渗透测试操作都有合法授权
"""

import logging
from typing import Optional, Tuple

from voss.core.models import AuthorizationDocument, AuthorizationStatus
from voss.utils.auth_store import AuthorizationStore
from voss.utils.validators.document_validator import DocumentValidator, ValidationResult

logger = logging.getLogger(__name__)


class AuthorizationChecker:
    """
    授权检查器
    
    管理和验证系统的授权状态，集成文件上传验证功能。
    支持两种授权方式：
    1. 声明授权：用户通过命令行直接声明授权
    2. 正式文档授权：用户上传授权文件进行验证
    """
    
    def __init__(
        self,
        store: Optional[AuthorizationStore] = None,
        validator: Optional[DocumentValidator] = None
    ) -> None:
        """
        初始化授权检查器
        
        Args:
            store: 授权存储层实例，如果为None则创建默认实例
            validator: 文档验证器实例，如果为None则创建默认实例
        """
        self._store = store or AuthorizationStore()
        self._validator = validator or DocumentValidator()
    
    @property
    def store(self) -> AuthorizationStore:
        """
        获取授权存储层
        """
        return self._store
    
    @property
    def is_authorized(self) -> bool:
        """
        检查系统是否已授权
        
        Returns:
            bool: True表示系统已授权且未过期
        """
        return self._store.is_authorized()
    
    def get_current_auth(self) -> Optional[AuthorizationDocument]:
        """
        获取当前有效的授权记录
        
        Returns:
            当前有效授权文档，无授权则返回None
        """
        return self._store.current_auth
    
    def authorize_with_declaration(
        self,
        target: str
    ) -> Tuple[bool, Optional[str]]:
        """
        使用声明方式进行授权
        
        Args:
            target: 被测目标地址（域名或IP）
            
        Returns:
            Tuple[bool, Optional[str]]: 
                - 第一个元素：True表示授权成功
                - 第二个元素：成功时为授权信息，失败时为错误信息
        """
        try:
            document = self._store.create_authorization(
                target=target,
                is_declared=True
            )
            
            success_msg = (
                f"声明授权成功！\n"
                f"   授权ID: {document.auth_id}\n"
                f"   目标: {document.target}\n"
                f"   有效期: {document.authorized_at.strftime('%Y-%m-%d')} 至 "
                f"{document.expires_at.strftime('%Y-%m-%d')}\n"
                f"   系统已解锁，所有功能可用"
            )
            
            logger.info(f"声明授权成功: {document.auth_id}")
            
            return (True, success_msg)
            
        except ValueError as e:
            error_msg = f"创建授权记录失败: {str(e)}"
            logger.error(error_msg)
            return (False, error_msg)
        
        except Exception as e:
            error_msg = f"授权过程发生异常: {str(e)}"
            logger.error(error_msg)
            return (False, error_msg)
    
    def authorize_with_document(
        self,
        target: str,
        document_path: str
    ) -> Tuple[bool, Optional[str]]:
        """
        使用授权文件进行授权
        
        验证文件并创建授权记录。
        
        Args:
            target: 被测目标地址（域名或IP）
            document_path: 授权文件路径
            
        Returns:
            Tuple[bool, Optional[str]]: 
                - 第一个元素：True表示授权成功
                - 第二个元素：成功时为授权信息，失败时为错误信息
        """
        
        # 1. 验证文件
        validation_result = self._validator.validate(document_path)
        
        if not validation_result.success:
            error_msg = f"授权文件验证失败: {validation_result.error_message}"
            logger.warning(error_msg)
            return (False, error_msg)
        
        # 2. 创建授权记录
        try:
            document = self._store.create_authorization(
                target=target,
                document_path=document_path,
                document_hash=validation_result.file_hash,
                is_declared=False
            )
            
            success_msg = (
                f"正式文档授权成功！\n"
                f"   授权ID: {document.auth_id}\n"
                f"   目标: {document.target}\n"
                f"   有效期: {document.authorized_at.strftime('%Y-%m-%d')} 至 "
                f"{document.expires_at.strftime('%Y-%m-%d')}\n"
                f"   文件大小: {validation_result.file_size / 1024:.2f} KB\n"
                f"   系统已解锁，所有功能可用"
            )
            
            logger.info(f"正式文档授权成功: {document.auth_id}")
            
            return (True, success_msg)
            
        except ValueError as e:
            error_msg = f"创建授权记录失败: {str(e)}"
            logger.error(error_msg)
            return (False, error_msg)
        
        except Exception as e:
            error_msg = f"授权过程发生异常: {str(e)}"
            logger.error(error_msg)
            return (False, error_msg)
    
    def check_authorization_with_expiry(self) -> Tuple[bool, Optional[str]]:
        """
        检查授权状态（含过期校验）
        
        检查当前授权状态并同时校验过期时间。
        
        Returns:
            Tuple[bool, Optional[str]]: 
                - 第一个元素：True表示已授权且未过期
                - 第二个元素：失败时的错误信息
        """
        
        current_auth = self.get_current_auth()
        
        if current_auth is None:
            return (False, "系统未授权，请先使用授权命令")
        
        if not current_auth.is_valid:
            if current_auth.status == AuthorizationStatus.EXPIRED:
                return (False, "授权已过期，请重新授权")
            elif current_auth.status == AuthorizationStatus.REVOKED:
                return (False, "授权已被撤销，请重新授权")
            else:
                return (False, "授权状态异常，请联系管理员")
        
        return (True, None)
    
    def revoke_authorization(self) -> Tuple[bool, str]:
        """
        撤销当前授权
        
        Returns:
            Tuple[bool, str]: 
                - 第一个元素：True表示撤销成功
                - 第二个元素：结果信息
        """
        if not self.is_authorized:
            return (False, "当前无授权记录")
        
        success = self._store.revoke_authorization()
        
        if success:
            return (True, "已撤销授权，系统已锁定")
        else:
            return (False, "撤销授权失败")
    
    def get_authorization_status(self) -> str:
        """
        获取授权状态信息（用于显示给用户）
        
        Returns:
            str: 格式化的授权状态信息
        """
        current_auth = self.get_current_auth()
        
        if current_auth is None:
            return "当前无授权记录，请使用授权命令"
        
        status_info = (
            f"\n{'='*60}\n"
            f"授权状态信息\n"
            f"{'='*60}\n"
            f"  授权ID: {current_auth.auth_id}\n"
            f"  目标地址: {current_auth.target}\n"
            f"  授权类型: {'声明授权' if current_auth.is_declared else '正式文档授权'}\n"
            f"  授权时间: {current_auth.authorized_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"  到期时间: {current_auth.expires_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"  剩余天数: {current_auth.days_remaining}天\n"
            f"  授权状态: {current_auth.status.value}\n"
        )
        
        if not current_auth.is_declared and current_auth.document_hash:
            status_info += f"  文件哈希: {current_auth.document_hash[:50]}...\n"
        
        status_info += f"{'='*60}\n"
        
        return status_info
