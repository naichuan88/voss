# -*- coding: utf-8 -*-
"""
Tests for the hader interactive session.
"""

from pathlib import Path

from rich.console import Console

from voss.core.hader_session import HaderInteractiveSession
from voss.core.state_machine import VossState, VossStateMachine
from voss.core.stream_event import StreamEvent, StreamEventType
from voss.core.tool_system import tool_execution_system
from voss.config import clear_settings_cache
from voss.utils.auth_store import AuthorizationStore
from voss.utils.authorization import AuthorizationChecker


class FakeAdapter:
    def __init__(self):
        self.session_id = "fake_hader_session"
        self.calls = []

    def react_chat_stream(self, messages):
        self.calls.append(list(messages))
        yield StreamEvent(
            event_type=StreamEventType.FINAL_ANSWER,
            content=f"reply-{len(self.calls)}",
            is_complete=True,
        )


def _authorized_checker(tmp_path: Path) -> AuthorizationChecker:
    store = AuthorizationStore(storage_dir=str(tmp_path))
    checker = AuthorizationChecker(store=store)
    success, _ = checker.authorize_with_declaration("example.com")
    assert success
    return checker


def _console() -> Console:
    return Console(record=True, force_terminal=False)


def setup_function():
    clear_settings_cache()
    tool_execution_system._tool_whitelist.clear()
    tool_execution_system._tool_contexts.clear()
    tool_execution_system.clear_registered_executors()


def test_run_keeps_multi_turn_history(tmp_path):
    adapter = FakeAdapter()
    inputs = iter(["first", "second", "/exit"])
    session = HaderInteractiveSession(
        adapter=adapter,
        auth_checker=_authorized_checker(tmp_path),
        state_machine=VossStateMachine(),
        console=_console(),
        prompt_reader=lambda: next(inputs),
    )

    session.run()

    assert len(adapter.calls) == 2
    assert adapter.calls[0][-1] == {"type": "human", "content": "first"}
    assert adapter.calls[1][-3:] == [
        {"type": "human", "content": "first"},
        {"type": "ai", "content": "reply-1"},
        {"type": "human", "content": "second"},
    ]
    assert session.state_machine.current_state == VossState.READY


def test_clear_command_resets_history(tmp_path):
    adapter = FakeAdapter()
    inputs = iter(["hello", "/clear", "/exit"])
    session = HaderInteractiveSession(
        adapter=adapter,
        auth_checker=_authorized_checker(tmp_path),
        state_machine=VossStateMachine(),
        console=_console(),
        prompt_reader=lambda: next(inputs),
    )

    session.run()

    assert len(adapter.calls) == 1
    assert session.history == []


def test_status_help_and_eof_are_handled(tmp_path):
    adapter = FakeAdapter()
    inputs = iter(["/help", "/status"])

    def prompt_reader():
        try:
            return next(inputs)
        except StopIteration:
            raise EOFError

    session = HaderInteractiveSession(
        adapter=adapter,
        auth_checker=_authorized_checker(tmp_path),
        state_machine=VossStateMachine(),
        console=_console(),
        prompt_reader=prompt_reader,
    )

    session.run()

    assert adapter.calls == []
    assert "已退出 hader 交互模式" in session.console.export_text()


def test_run_once_requires_authorization(tmp_path):
    adapter = FakeAdapter()
    checker = AuthorizationChecker(store=AuthorizationStore(storage_dir=str(tmp_path)))
    session = HaderInteractiveSession(
        adapter=adapter,
        auth_checker=checker,
        state_machine=VossStateMachine(),
        console=_console(),
    )

    result = session.run_once("hello")

    assert result == ""
    assert adapter.calls == []
    assert "系统未授权" in session.console.export_text()


def test_hader_history_limit_comes_from_config(tmp_path, monkeypatch):
    monkeypatch.setenv("VOSS_HADER_MAX_HISTORY_MESSAGES", "2")
    clear_settings_cache()

    session = HaderInteractiveSession(
        adapter=FakeAdapter(),
        auth_checker=_authorized_checker(tmp_path),
        state_machine=VossStateMachine(),
        console=_console(),
    )

    assert session.max_history_messages == 2
