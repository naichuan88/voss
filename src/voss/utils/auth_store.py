# -*- coding: utf-8 -*-
"""
授权存储层模块
持久化管理用户授权记录
"""

import json
import logging
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

from voss.core.models import AuthorizationDocument, AuthorizationStatus

logger = logging.getLogger(__name__)


class AuthorizationStore:
    """
    授权存储层
    
    负责授权记录的增删查改和持久化存储。
    使用JSON文件作为后端存储，程序重启后授权状态不丢失。
    """
    
    # 默认授权有效期：90天
    DEFAULT_VALIDITY_DAYS = 90
    
    def __init__(self, storage_dir: Optional[str] = None, filename: Optional[str] = None) -> None:
        """
        初始化授权存储层
        
        Args:
            storage_dir: 存储目录路径
            filename: 存储文件名
        """
        if storage_dir is None or filename is None:
            from voss.config import get_settings

            settings = get_settings()
            storage_dir = storage_dir or settings.storage.auth_dir
            filename = filename or settings.storage.auth_file

        self._storage_dir = Path(storage_dir)
        self._store_path = self._storage_dir / filename
        self._records: Dict[str, AuthorizationDocument] = {}
        
        # 确保存储目录存在
        self._ensure_storage_dir()
        
        # 从文件加载已有记录
        self._load_from_file()
    
    @property
    def current_auth(self) -> Optional[AuthorizationDocument]:
        """
        获取当前有效的授权记录
        
        Returns:
            当前有效授权文档，无授权则返回None
        """
        if not self._records:
            return None
        
        # 查找状态为ACTIVE且未过期的记录
        for record in self._records.values():
            if record.is_valid:
                return record
        
        return None
    
    def is_authorized(self) -> bool:
        """
        检查系统是否已授权
        
        Returns:
            bool: True表示系统已授权且未过期
        """
        auth = self.current_auth
        return auth is not None and auth.is_valid
    
    def create_authorization(
        self,
        target: str,
        document_path: Optional[str] = None,
        document_hash: Optional[str] = None,
        is_declared: bool = False,
        validity_days: int = None
    ) -> AuthorizationDocument:
        """
        创建新的授权记录
        
        Args:
            target: 被测目标地址
            document_path: 授权文件路径（正式文档授权时使用）
            document_hash: 文件SHA256哈希值
            is_declared: 是否为声明授权
            validity_days: 有效期天数（默认使用DEFAULT_VALIDITY_DAYS）
            
        Returns:
            新创建的AuthorizationDocument实例
        """
        if not target or not target.strip():
            raise ValueError("目标地址不能为空")
        
        # 如果已有授权记录，先撤销旧记录
        if self.current_auth:
            self.revoke_authorization(self.current_auth.auth_id)
        
        # 设置有效期
        days = validity_days or self.DEFAULT_VALIDITY_DAYS
        now = datetime.now()
        
        # 创建授权ID（格式：auth_YYYYMMDD_uuid）
        auth_id = f"auth_{now.strftime('%Y%m%d')}_{uuid.uuid4()}"
        
        # 创建授权文档对象
        document = AuthorizationDocument(
            auth_id=auth_id,
            target=target.strip(),
            document_path=document_path.strip() if document_path else None,
            document_hash=document_hash.strip() if document_hash else None,
            authorized_at=now,
            expires_at=now + timedelta(days=days),
            status=AuthorizationStatus.ACTIVE,
            is_declared=is_declared
        )
        
        # 存储到内存
        self._records[auth_id] = document
        
        # 持久化到文件
        self._save_to_file()
        
        logger.info(f"创建授权记录成功: {auth_id}, 目标: {target}, 类型: {'声明授权' if is_declared else '正式文档授权'}")
        
        return document
    
    def get_authorization(self, auth_id: str) -> Optional[AuthorizationDocument]:
        """
        根据授权ID获取授权记录
        
        Args:
            auth_id: 授权唯一标识符
            
        Returns:
            AuthorizationDocument实例，不存在则返回None
        """
        record = self._records.get(auth_id)
        
        # 检查是否过期并自动更新状态
        if record and not record.is_valid:
            self._save_to_file()
        
        return record
    
    def get_all_authorizations(self) -> List[AuthorizationDocument]:
        """
        获取所有授权记录列表
        
        Returns:
            包含所有授权记录的列表
        """
        # 自动检查并更新过期记录
        has_expired = False
        for record in self._records.values():
            if record.status == AuthorizationStatus.ACTIVE and not record.is_valid:
                has_expired = True
                break
        
        if has_expired:
            self._save_to_file()
        
        return list(self._records.values())
    
    def revoke_authorization(self, auth_id: str = None) -> bool:
        """
        撤销授权
        
        Args:
            auth_id: 授权ID，如果为None则撤销当前所有有效授权
            
        Returns:
            bool: True表示撤销成功，False表示未找到记录
        """
        if auth_id is None:
            # 撤销当前有效授权
            current = self.current_auth
            if current is None:
                logger.warning("尝试撤销授权但当前无有效授权")
                return False
            
            auth_id = current.auth_id
        
        if auth_id not in self._records:
            logger.warning(f"未找到授权记录: {auth_id}")
            return False
        
        # 标记为撤销
        self._records[auth_id].status = AuthorizationStatus.REVOKED
        
        # 持久化
        self._save_to_file()
        
        logger.info(f"撤销授权成功: {auth_id}")
        
        return True
    
    def clear_all(self) -> None:
        """
        清除所有授权记录
        """
        self._records.clear()
        self._save_to_file()
        logger.info("已清除所有授权记录")
    
    def refresh_status(self) -> None:
        """
        刷新所有授权记录的状态
        
        检查过期记录并更新状态，通常在程序启动或定期任务中调用。
        """
        changed = False
        
        for record in self._records.values():
            if record.status == AuthorizationStatus.ACTIVE:
                if datetime.now() > record.expires_at:
                    record.status = AuthorizationStatus.EXPIRED
                    changed = True
                    logger.info(f"授权已过期: {record.auth_id}")
        
        if changed:
            self._save_to_file()
    
    def _ensure_storage_dir(self) -> None:
        """
        确保存储目录存在
        """
        if not self._storage_dir.exists():
            self._storage_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"创建存储目录: {self._storage_dir}")
    
    def _load_from_file(self) -> None:
        """
        从文件加载授权记录
        """
        if not self._store_path.exists():
            logger.debug("授权存储文件不存在，将创建新文件")
            return
        
        try:
            with open(self._store_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if isinstance(data, list):
                for item in data:
                    try:
                        doc = AuthorizationDocument.from_dict(item)
                        self._records[doc.auth_id] = doc
                    except Exception as e:
                        logger.error(f"加载授权记录失败: {e}, 数据: {item}")
            
            logger.info(f"从文件加载了 {len(self._records)} 条授权记录")
            
            # 刷新状态
            self.refresh_status()
            
        except json.JSONDecodeError as e:
            logger.error(f"解析授权存储文件失败: {e}")
        except Exception as e:
            logger.error(f"加载授权记录异常: {e}")
    
    def _save_to_file(self) -> None:
        """
        保存授权记录到文件
        """
        try:
            data = [record.to_dict() for record in self._records.values()]
            
            with open(self._store_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"保存了 {len(data)} 条授权记录到文件")
            
        except Exception as e:
            logger.error(f"保存授权记录失败: {e}")
            raise
