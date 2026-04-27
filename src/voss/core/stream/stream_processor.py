# -*- coding: utf-8 -*-
"""
流式输出处理器模块
负责处理和显示 StreamEvent，确保与 PenTestAGENT 的一致性
"""

from typing import Generator
from voss.core.stream_event import StreamEvent, StreamEventType


class StreamProcessor:
    """
    流式输出处理器
    
    负责处理和显示 StreamEvent，提供一致的流式输出体验
    """
    
    def process_stream(self, stream: Generator[StreamEvent, None, None]) -> str:
        """
        处理流式输出
        
        Args:
            stream: StreamEvent 生成器
        
        Returns:
            str: 完整的输出内容
        """
        full_content = ""
        
        for event in stream:
            self._display_event(event)
            if event.event_type == StreamEventType.FINAL_ANSWER:
                full_content = event.content
        
        return full_content
    
    def _display_event(self, event: StreamEvent) -> None:
        """
        显示单个 StreamEvent
        
        Args:
            event: StreamEvent 对象
        """
        if event.event_type == StreamEventType.THOUGHT:
            # 思考过程
            if event.content:
                print("\n[思考]")
                print(event.content)
        
        elif event.event_type == StreamEventType.ACTION:
            # 工具调用
            print(f"\n[调用工具] {event.tool_name}")
            if event.tool_input:
                # 参数过长时截断
                params_str = str(event.tool_input)
                if len(params_str) > 100:
                    params_str = params_str[:100] + "..."
                print(f"  参数: {params_str}")
        
        elif event.event_type == StreamEventType.OBSERVATION:
            # 执行结果
            print("\n[执行结果]")
            obs_display = event.content[:500]
            if len(event.content) > 500:
                obs_display += "..."
            print(obs_display)
        
        elif event.event_type == StreamEventType.FINAL_ANSWER:
            # 最终答案
            print(f"\nAI: {event.content}")
        
        elif event.event_type == StreamEventType.ERROR:
            # 错误信息
            print(f"\n[错误] {event.content}")
        
        elif event.event_type == StreamEventType.CONFIRM_REQUEST:
            # 确认请求
            print(f"\n{'='*50}")
            print("安全确认")
            print(f"{'='*50}")
            print(f"\n该命令属于【{event.risk_level}】级别操作：")
            print(f"  - 命令: {event.content}")
            print(f"  - 风险: {event.risk_description}")
        
        elif event.event_type == StreamEventType.CONFIRM_RESULT:
            # 确认结果
            if event.content.lower() in ['y', 'yes', '是']:
                print("用户确认执行，继续...\n")
            else:
                print("用户拒绝执行，已取消\n")


# 全局流式处理器实例
stream_processor = StreamProcessor()
