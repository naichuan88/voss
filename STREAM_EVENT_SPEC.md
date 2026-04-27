# 流式输出接口规范

## 1. 概述

本规范定义了 VOSS 和 PenTestAGENT 之间统一的流式输出接口，确保两者在流式输出事件类型和处理逻辑上的一致性，提供一致的流式输出体验。

## 2. 核心数据结构

### 2.1 StreamEventType 枚举

```python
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
```

### 2.2 StreamEvent 数据类

```python
from dataclasses import dataclass
from typing import Any, Dict, Optional

@dataclass
class StreamEvent:
    """
    流式输出事件数据类
    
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
```

## 3. 流式输出方法规范

### 3.1 方法命名

所有流式输出方法应遵循以下命名规范：
- 对于原有的非流式方法 `method()`，对应的流式方法应为 `method_stream()`

### 3.2 返回类型

流式输出方法应返回 `Generator[StreamEvent, None, None]`，即生成 StreamEvent 对象的生成器。

### 3.3 事件类型使用

| 事件类型 | 用途 | 必要字段 |
|---------|------|---------|
| THOUGHT | 思考过程 | content |
| ACTION | 工具调用 | content, tool_name, tool_input |
| OBSERVATION | 执行结果 | content |
| FINAL_ANSWER | 最终答案 | content, is_complete=True |
| ERROR | 错误信息 | content |
| CONFIRM_REQUEST | 确认请求 | content, risk_level, risk_description |
| CONFIRM_RESULT | 确认结果 | content |

## 4. 实现示例

### 4.1 VOSS 实现

VOSS 已实现完整的流式输出接口，包括：
- `react_chat_stream()`: ReAct 模式的流式聊天
- `chat_stream()`: 普通流式聊天
- `generate_stream()`: 流式文本生成

### 4.2 PenTestAGENT 迁移建议

1. **创建 StreamEvent 相关文件**：
   - 将 `voss/core/models/stream_event.py` 复制到 `PenTestAGENT/core/models/stream_event.py`

2. **更新 models 模块**：
   - 修改 `PenTestAGENT/core/agent/models.py`，导入并导出 StreamEvent 相关类
   - 为 StreamChunk 添加 to_stream_event() 方法以保持向后兼容

3. **更新流式输出方法**：
   - 修改 `run_stream()` 等方法，返回 StreamEvent 生成器
   - 更新事件处理逻辑，使用 StreamEventType 枚举

4. **更新聊天处理器**：
   - 修改 `ChatHandler._display_stream_chunk()` 方法，支持处理 StreamEvent

## 5. 事件处理规范

### 5.1 显示逻辑

流式输出事件应按照以下规则显示：

- **THOUGHT**：显示为青色的「思考」区块
- **ACTION**：显示为绿色的「调用工具」区块，包含工具名称和参数
- **OBSERVATION**：显示为黄色的「执行结果」区块
- **FINAL_ANSWER**：显示为绿色的「AI:」前缀的最终答案
- **ERROR**：显示为红色的「错误」区块
- **CONFIRM_REQUEST**：显示为黄色的安全警告区块
- **CONFIRM_RESULT**：显示为绿色或红色的确认结果

### 5.2 错误处理

流式输出过程中的错误应通过 ERROR 类型的 StreamEvent 进行传递，确保错误信息能够被正确显示。

## 6. 兼容性

为保持向后兼容，现有代码可以继续使用 StreamChunk，但建议逐步迁移到 StreamEvent。对于同时使用 VOSS 和 PenTestAGENT 的场景，应优先使用 StreamEvent 以确保一致性。

## 7. 测试建议

- 测试各种类型的 StreamEvent 是否能正确生成和显示
- 测试流式输出的完整性和顺序
- 测试错误情况下的事件处理
- 测试与现有代码的兼容性
