# -*- coding: utf-8 -*-
"""
文档验证器模块
验证授权文件的基本合法性
"""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class ValidationResult:
    """
    验证结果数据类
    """
    
    is_valid: bool
    error_message: Optional[str] = None
    file_hash: Optional[str] = None
    file_size: int = 0
    
    @property
    def success(self) -> bool:
        """
        验证是否成功的别名
        """
        return self.is_valid


class DocumentValidator:
    """
    文档验证器
    
    验证上传的授权文件是否存在且可读，并计算文件哈希值。
    """
    
    def __init__(self) -> None:
        """
        初始化文档验证器
        """
        pass
    
    def validate(self, file_path: str) -> ValidationResult:
        """
        验证授权文件
        
        检查文件是否存在、可读，并计算SHA256哈希值。
        
        Args:
            file_path: 授权文件路径
            
        Returns:
            ValidationResult: 验证结果对象
        """
        
        # 1. 检查路径是否为空
        if not file_path or not file_path.strip():
            return ValidationResult(
                is_valid=False,
                error_message="请提供授权文件路径"
            )
        
        # 2. 标准化路径
        normalized_path = Path(file_path).resolve()
        
        # 3. 检查文件是否存在
        if not normalized_path.exists():
            return ValidationResult(
                is_valid=False,
                error_message=f"授权文件不存在: {file_path}"
            )
        
        # 4. 检查是否为文件（非目录）
        if not normalized_path.is_file():
            return ValidationResult(
                is_valid=False,
                error_message=f"指定路径不是有效文件: {file_path}"
            )
        
        # 5. 检查文件是否可读
        if not os.access(normalized_path, os.R_OK):
            return ValidationResult(
                is_valid=False,
                error_message=f"授权文件无法读取（权限不足）: {file_path}"
            )
        
        # 6. 获取文件大小
        try:
            file_size = normalized_path.stat().st_size
            
            # 检查文件是否为空
            if file_size == 0:
                return ValidationResult(
                    is_valid=False,
                    error_message="授权文件为空文件"
                )
            
        except OSError as e:
            return ValidationResult(
                is_valid=False,
                error_message=f"无法获取文件信息: {str(e)}"
            )
        
        # 7. 计算文件SHA256哈希
        try:
            file_hash = self._calculate_sha256(normalized_path)
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                error_message=f"计算文件哈希失败: {str(e)}"
            )
        
        # 8. 验证通过
        return ValidationResult(
            is_valid=True,
            file_hash=file_hash,
            file_size=file_size
        )
    
    def _calculate_sha256(self, file_path: Path, chunk_size: int = 8192) -> str:
        """
        计算文件的SHA256哈希值
        
        使用分块读取方式处理大文件，避免内存溢出。
        
        Args:
            file_path: 文件路径对象
            chunk_size: 每次读取的块大小（字节），默认8KB
            
        Returns:
            str: SHA256哈希值（格式：sha256:hex_string）
        """
        sha256_hash = hashlib.sha256()
        
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                sha256_hash.update(chunk)
        
        return f"sha256:{sha256_hash.hexdigest()}"
