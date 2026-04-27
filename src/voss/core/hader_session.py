# -*- coding: utf-8 -*-
"""
hader interactive session.

This module owns the long-running conversation loop so CLI commands stay thin
and the hader workflow can be tested without spawning a real terminal.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from voss.config import get_settings
from voss.core.llm.react_adapter import VossReActAdapter
from voss.core.state_machine import VossState, VossStateMachine
from voss.core.stream.stream_processor import stream_processor
from voss.core.tool_system import tool_execution_system
from voss.utils.authorization import AuthorizationChecker

PromptReader = Callable[[], str]


@dataclass
class HaderInteractiveSession:
    """Stateful hader conversation session."""

    adapter: VossReActAdapter
    auth_checker: AuthorizationChecker
    state_machine: VossStateMachine
    console: Console
    brand_name: str = "工珮 VOSS"
    max_history_messages: Optional[int] = None
    prompt_reader: Optional[PromptReader] = None
    history: list[dict[str, str]] = field(default_factory=list)
    should_exit: bool = False

    def __post_init__(self) -> None:
        if self.max_history_messages is None:
            self.max_history_messages = get_settings().hader.max_history_messages

    def run(self, initial_request: Optional[str] = None) -> None:
        """Run a persistent interactive hader session."""
        self._print_welcome()

        if initial_request and initial_request.strip():
            self.run_once(initial_request)

        while not self.should_exit:
            try:
                user_input = self._read_input()
            except (KeyboardInterrupt, EOFError):
                self._print_exit()
                break

            if not user_input.strip():
                continue

            if self.handle_command(user_input):
                continue

            self.run_once(user_input)

    def run_once(self, request: str) -> str:
        """Process one user request and return the final answer text."""
        request = request.strip()
        if not request:
            return ""

        if self.handle_command(request):
            return ""

        authorized, error_message = self._check_authorization()
        if not authorized:
            self.console.print(
                Panel(str(error_message), title="授权检查未通过", border_style="red")
            )
            return ""

        self._set_running()
        self.history.append({"type": "human", "content": request})

        try:
            final_answer = stream_processor.process_stream(
                self.adapter.react_chat_stream(self._context_window())
            )
        except Exception as exc:
            self._set_failed()
            self.console.print(
                Panel(f"hader 生成失败: {exc}", title="执行失败", border_style="red")
            )
            return ""
        else:
            if final_answer:
                self.history.append({"type": "ai", "content": final_answer})
            self._trim_history()
            return final_answer
        finally:
            self._set_ready()

    def handle_command(self, input_text: str) -> bool:
        """
        Handle an internal slash command.

        Returns True when the input was a command, otherwise False.
        """
        command = input_text.strip().lower()
        if not command.startswith("/"):
            return False

        if command in {"/exit", "/quit"}:
            self.should_exit = True
            self._print_exit()
            return True

        if command == "/help":
            self.console.print(
                Panel(
                    "\n".join(
                        [
                            "/help   查看交互命令",
                            "/status 查看当前授权与状态机状态",
                            "/clear  清空当前会话上下文",
                            "/exit   退出 hader 会话",
                            "/quit   退出 hader 会话",
                        ]
                    ),
                    title="hader 命令",
                    border_style="cyan",
                )
            )
            return True

        if command == "/status":
            self.console.print(
                Panel(
                    f"{self.auth_checker.get_authorization_status()}\n"
                    f"当前状态机状态: {self.state_machine.current_state.value}",
                    title="会话状态",
                    border_style="blue",
                )
            )
            return True

        if command == "/clear":
            self.history.clear()
            self.console.print(Panel("已清空当前会话上下文", border_style="green"))
            return True

        self.console.print(
            Panel(f"未知命令: {input_text}\n输入 /help 查看可用命令。", border_style="yellow")
        )
        return True

    def _read_input(self) -> str:
        if self.prompt_reader is not None:
            return self.prompt_reader()
        return Prompt.ask("[bold green]hader[/bold green]")

    def _print_welcome(self) -> None:
        self.console.print(
            Panel.fit(
                f"[bold green]{self.brand_name}[/bold green]\n"
                "hader 交互模式已启动。输入 /help 查看命令，输入 /exit 退出。",
                border_style="green",
            )
        )

    def _print_exit(self) -> None:
        self.console.print(Panel("已退出 hader 交互模式", border_style="green"))

    def _check_authorization(self) -> tuple[bool, Optional[str]]:
        self._sync_state_from_authorization()
        return self.auth_checker.check_authorization_with_expiry()

    def _sync_state_from_authorization(self) -> None:
        if self.state_machine.current_state == VossState.UNINITIALIZED:
            self.state_machine.transition(VossState.UNAUTHORIZED)

        document = self.auth_checker.get_current_auth()
        if document is None or self.state_machine.current_state != VossState.UNAUTHORIZED:
            if document is not None:
                self._ensure_tool_context(document.target)
            return

        if document.is_declared:
            self.state_machine.transition(VossState.DECLARED_AUTH, target=document.target)
        else:
            self.state_machine.transition(
                VossState.DOCUMENT_AUTH,
                target=document.target,
                document_path=document.document_path,
            )
        self.state_machine.transition(VossState.READY)
        self._ensure_tool_context(document.target)

    def _ensure_tool_context(self, target: str) -> None:
        if tool_execution_system.get_tool_context(self.adapter.session_id) is None:
            settings = get_settings()
            tool_execution_system.create_tool_context(
                session_id=self.adapter.session_id,
                asset_scope={target},
                allowed_roots=set(settings.tools.allowed_roots),
                confirm_policy=settings.tools.confirm_policy,
            )

    def _set_running(self) -> None:
        if self.state_machine.current_state in {VossState.COMPLETED, VossState.FAILED}:
            self.state_machine.transition(VossState.READY)
        if self.state_machine.current_state == VossState.READY:
            self.state_machine.transition(VossState.RUNNING)

    def _set_failed(self) -> None:
        if self.state_machine.current_state == VossState.RUNNING:
            self.state_machine.transition(VossState.FAILED)

    def _set_ready(self) -> None:
        if self.state_machine.current_state == VossState.RUNNING:
            self.state_machine.transition(VossState.COMPLETED)
        if self.state_machine.current_state in {VossState.COMPLETED, VossState.FAILED}:
            self.state_machine.transition(VossState.READY)

    def _context_window(self) -> list[dict[str, str]]:
        return self.history[-self.max_history_messages :]

    def _trim_history(self) -> None:
        if len(self.history) > self.max_history_messages:
            self.history = self.history[-self.max_history_messages :]
