# -*- coding: utf-8 -*-
"""
VossReActAdapter 模块
负责 LLM 适配、事件转换、工具上下文和审计，确保与 VOSS 现有 LLM 接口的兼容性，实现 ReAct 能力的集成。
"""

import logging
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

from langchain_core.language_models import BaseLanguageModel
from langchain_core.tools import BaseTool
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langchain_openai import ChatOpenAI
from openai import OpenAIError

from voss.config import get_settings
from voss.core.stream_event import StreamEvent, StreamEventType
from voss.core.tool_system import tool_execution_system

logger = logging.getLogger(__name__)


class VossReActAdapter:
    """
    VossReActAdapter 类
    负责 LLM 适配、事件转换、工具上下文和审计，确保与 VOSS 现有 LLM 接口的兼容性，实现 ReAct 能力的集成。
    """

    def __init__(
        self,
        llm: Optional[BaseLanguageModel] = None,
        tools: Optional[List[BaseTool]] = None,
        session_id: Optional[str] = None,
    ):
        """
        初始化 VossReActAdapter

        Args:
            llm: 语言模型实例，如果为 None，则使用默认的 ChatOpenAI
            tools: 工具列表，用于 ReAct 模式的工具调用
            session_id: 绑定工具安全上下文的会话ID
        """
        self._llm = llm
        self.session_id = session_id or f"react_{uuid.uuid4().hex}"
        self._tools: List[BaseTool] = []
        self._audit_logs: List[Dict[str, Any]] = []
        self._tool_context: Dict[str, Any] = {}

        for tool in tools or []:
            self.add_tool(tool)
    
    @property
    def llm(self) -> BaseLanguageModel:
        """
        获取语言模型实例
        如果未设置，则尝试创建默认的 ChatOpenAI
        """
        if self._llm is None:
            try:
                settings = get_settings()
                kwargs: dict[str, Any] = {
                    "model": settings.llm.model,
                    "temperature": settings.llm.temperature,
                    "timeout": settings.llm.timeout_seconds,
                }
                if settings.llm.base_url:
                    kwargs["base_url"] = settings.llm.base_url
                if settings.llm.api_key:
                    kwargs["api_key"] = settings.llm.api_key
                self._llm = ChatOpenAI(**kwargs)
            except Exception as e:
                raise OpenAIError(f"无法创建默认的 ChatOpenAI 实例: {str(e)}")
        return self._llm

    def add_tool(self, tool: BaseTool) -> None:
        """
        添加工具到适配器

        Args:
            tool: 要添加的工具
        """
        self.remove_tool(tool.name)
        self._tools.append(tool)
        tool_execution_system.register_tool_executor(
            tool.name,
            lambda params, registered_tool=tool: registered_tool.invoke(params),
        )

    def remove_tool(self, tool_name: str) -> None:
        """
        从适配器中移除工具

        Args:
            tool_name: 要移除的工具名称
        """
        self._tools = [tool for tool in self._tools if tool.name != tool_name]
        tool_execution_system.unregister_tool_executor(tool_name)

    def get_tools(self) -> List[BaseTool]:
        """
        获取所有工具

        Returns:
            工具列表
        """
        return self._tools

    def update_tool_context(self, context: Dict[str, Any]) -> None:
        """
        更新工具上下文

        Args:
            context: 工具上下文
        """
        self._tool_context.update(context)

    def clear_tool_context(self) -> None:
        """
        清空工具上下文
        """
        self._tool_context.clear()

    def get_audit_logs(self) -> List[Dict[str, Any]]:
        """
        获取审计日志

        Returns:
            审计日志列表
        """
        return self._audit_logs

    def clear_audit_logs(self) -> None:
        """
        清空审计日志
        """
        self._audit_logs.clear()

    def _log_audit(self, event_type: str, message: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """
        记录审计日志

        Args:
            event_type: 事件类型
            message: 日志消息
            metadata: 元数据
        """
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "message": message,
            "metadata": metadata or {}
        }
        self._audit_logs.append(log_entry)
        logger.info(f"[{event_type}] {message}")

    def _convert_to_langchain_message(self, voss_event: Dict[str, Any]) -> BaseMessage:
        """
        将 VOSS 事件转换为 LangChain 消息

        Args:
            voss_event: VOSS 事件

        Returns:
            LangChain 消息
        """
        event_type = voss_event.get("type")
        content = voss_event.get("content", "")

        if event_type == "human":
            return HumanMessage(content=content)
        elif event_type == "ai":
            return AIMessage(content=content)
        elif event_type == "tool":
            tool_call_id = voss_event.get("tool_call_id")
            tool_name = voss_event.get("tool_name")
            return ToolMessage(
                content=content,
                tool_call_id=tool_call_id,
                name=tool_name
            )
        else:
            return HumanMessage(content=content)

    def _convert_from_langchain_message(self, message: BaseMessage) -> Dict[str, Any]:
        """
        将 LangChain 消息转换为 VOSS 事件

        Args:
            message: LangChain 消息

        Returns:
            VOSS 事件
        """
        if isinstance(message, HumanMessage):
            return {
                "type": "human",
                "content": message.content
            }
        elif isinstance(message, AIMessage):
            event = {
                "type": "ai",
                "content": message.content
            }
            if message.tool_calls:
                event["tool_calls"] = [
                    self._normalize_tool_call(call)
                    for call in message.tool_calls
                ]
            return event
        elif isinstance(message, ToolMessage):
            return {
                "type": "tool",
                "content": message.content,
                "tool_call_id": message.tool_call_id,
                "tool_name": message.name
            }
        else:
            return {
                "type": "unknown",
                "content": str(message)
            }

    def _normalize_tool_args(self, raw_args: Any) -> Dict[str, Any]:
        """
        将不同 LLM SDK 产生的工具参数统一成 dict。
        """
        if raw_args is None:
            return {}
        if isinstance(raw_args, dict):
            return raw_args
        if isinstance(raw_args, str):
            stripped = raw_args.strip()
            if not stripped:
                return {}
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError:
                return {"input": raw_args}
            return parsed if isinstance(parsed, dict) else {"input": parsed}
        return {"input": raw_args}

    def _normalize_tool_call(self, tool_call: Any) -> Dict[str, Any]:
        """
        兼容 LangChain 标准 tool_calls 和 OpenAI 原始 function 调用结构。
        """
        if not isinstance(tool_call, dict):
            tool_call = {
                "id": getattr(tool_call, "id", None),
                "name": getattr(tool_call, "name", None),
                "args": getattr(tool_call, "args", None),
            }

        function_payload = tool_call.get("function") or {}
        tool_name = tool_call.get("name") or function_payload.get("name")
        raw_args = (
            tool_call.get("args")
            if "args" in tool_call
            else function_payload.get("arguments")
        )

        return {
            "id": tool_call.get("id") or tool_call.get("tool_call_id"),
            "name": tool_name,
            "args": self._normalize_tool_args(raw_args),
        }

    def _tool_call_id(self, normalized_call: Dict[str, Any]) -> str:
        return str(normalized_call.get("id") or f"call_{uuid.uuid4().hex}")

    def react_chat(self, messages: List[Dict[str, Any]], max_steps: int = 10) -> Dict[str, Any]:
        """
        执行 ReAct 模式的聊天

        Args:
            messages: VOSS 事件列表
            max_steps: 最大步骤数

        Returns:
            VOSS 事件
        """
        # 收集流式输出并返回最终结果
        full_content = ""
        for event in self.react_chat_stream(messages, max_steps):
            if event.event_type == StreamEventType.FINAL_ANSWER:
                full_content = event.content
        
        return {"type": "ai", "content": full_content}
    
    def react_chat_stream(self, messages: List[Dict[str, Any]], max_steps: int = 10) -> Generator[StreamEvent, None, None]:
        """
        执行 ReAct 模式的流式聊天

        Args:
            messages: VOSS 事件列表
            max_steps: 最大步骤数

        Yields:
            StreamEvent: 流式输出事件
        """
        self._log_audit("react_chat_start", "开始 ReAct 聊天", {"max_steps": max_steps})

        # 转换为 LangChain 消息
        langchain_messages = [self._convert_to_langchain_message(msg) for msg in messages]

        # 执行 ReAct 循环
        current_messages = list(langchain_messages)
        for step in range(max_steps):
            self._log_audit("react_step", f"执行 ReAct 步骤 {step + 1}")

            # 生成响应
            response = self.llm.invoke(current_messages, tools=self._tools)
            current_messages.append(response)

            # 检查是否有工具调用
            if hasattr(response, "tool_calls") and response.tool_calls:
                # 提取思考过程
                if hasattr(response, "content") and response.content:
                    yield StreamEvent(
                        event_type=StreamEventType.THOUGHT,
                        content=response.content
                    )
                
                for raw_tool_call in response.tool_calls:
                    tool_call = self._normalize_tool_call(raw_tool_call)
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    tool_call_id = self._tool_call_id(tool_call)

                    self._log_audit("tool_call", f"调用工具: {tool_name}", {"arguments": tool_args})

                    # 生成工具调用事件
                    yield StreamEvent(
                        event_type=StreamEventType.ACTION,
                        content=tool_name,
                        tool_name=tool_name,
                        tool_input=tool_args
                    )

                    if not tool_name:
                        error_msg = "工具调用缺少工具名称"
                        self._log_audit("tool_error", error_msg)
                        yield StreamEvent(
                            event_type=StreamEventType.ERROR,
                            content=error_msg
                        )
                        current_messages.append(ToolMessage(
                            content=error_msg,
                            tool_call_id=tool_call_id,
                            name=tool_name,
                        ))
                        continue

                    tool_result = tool_execution_system.execute_tool(
                        self.session_id,
                        tool_name,
                        tool_args,
                    )

                    if "error" in tool_result:
                        error_msg = str(tool_result["error"])
                        self._log_audit("tool_error", error_msg, {"tool_name": tool_name})
                        yield StreamEvent(
                            event_type=StreamEventType.ERROR,
                            content=error_msg
                        )
                        current_messages.append(ToolMessage(
                            content=error_msg,
                            tool_call_id=tool_call_id,
                            name=tool_name,
                        ))
                        continue

                    output = tool_result.get("output", "")
                    self._log_audit("tool_result", f"工具返回结果: {output}", {"tool_name": tool_name})

                    yield StreamEvent(
                        event_type=StreamEventType.OBSERVATION,
                        content=str(output)
                    )

                    current_messages.append(ToolMessage(
                        content=str(output),
                        tool_call_id=tool_call_id,
                        name=tool_name,
                    ))
            else:
                # 没有工具调用，生成最终答案事件
                if hasattr(response, "content") and response.content:
                    yield StreamEvent(
                        event_type=StreamEventType.FINAL_ANSWER,
                        content=response.content,
                        is_complete=True
                    )
                # 结束循环
                break

        self._log_audit("react_chat_end", "ReAct 聊天结束")

    def chat(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        执行普通聊天

        Args:
            messages: VOSS 事件列表

        Returns:
            VOSS 事件
        """
        # 收集流式输出并返回最终结果
        full_content = ""
        for event in self.chat_stream(messages):
            if event.event_type == StreamEventType.FINAL_ANSWER:
                full_content = event.content
        
        return {"type": "ai", "content": full_content}
    
    def chat_stream(self, messages: List[Dict[str, Any]]) -> Generator[StreamEvent, None, None]:
        """
        执行普通流式聊天

        Args:
            messages: VOSS 事件列表

        Yields:
            StreamEvent: 流式输出事件
        """
        self._log_audit("chat_start", "开始普通聊天")

        # 转换为 LangChain 消息
        langchain_messages = [self._convert_to_langchain_message(msg) for msg in messages]

        # 生成响应
        response = self.llm.invoke(langchain_messages)

        # 生成最终答案事件
        if hasattr(response, "content") and response.content:
            yield StreamEvent(
                event_type=StreamEventType.FINAL_ANSWER,
                content=response.content,
                is_complete=True
            )

        self._log_audit("chat_end", "普通聊天结束")

    def generate(self, prompt: str, **kwargs) -> str:
        """
        生成文本

        Args:
            prompt: 提示词
            **kwargs: 其他参数

        Returns:
            生成的文本
        """
        # 收集流式输出并返回最终结果
        full_content = ""
        for event in self.generate_stream(prompt, **kwargs):
            if event.event_type == StreamEventType.FINAL_ANSWER:
                full_content = event.content
        
        return full_content
    
    def generate_stream(self, prompt: str, **kwargs) -> Generator[StreamEvent, None, None]:
        """
        流式生成文本

        Args:
            prompt: 提示词
            **kwargs: 其他参数

        Yields:
            StreamEvent: 流式输出事件
        """
        self._log_audit("generate_start", "开始生成文本", {"prompt_length": len(prompt)})

        # 生成响应
        response = self.llm.invoke(prompt, **kwargs)

        # 提取文本
        if hasattr(response, "content"):
            text = response.content
        else:
            text = str(response)

        # 生成最终答案事件
        yield StreamEvent(
            event_type=StreamEventType.FINAL_ANSWER,
            content=text,
            is_complete=True
        )

        self._log_audit("generate_end", "文本生成结束", {"response_length": len(text)})
