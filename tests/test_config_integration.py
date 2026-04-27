# -*- coding: utf-8 -*-
"""
Runtime configuration integration tests.
"""

from voss.config import clear_settings_cache
from voss.core.llm.react_adapter import VossReActAdapter
from voss.utils.auth_store import AuthorizationStore


def test_authorization_store_uses_configured_path(tmp_path, monkeypatch):
    auth_dir = tmp_path / "auth"
    monkeypatch.setenv("VOSS_STORAGE_AUTH_DIR", str(auth_dir))
    monkeypatch.setenv("VOSS_STORAGE_AUTH_FILE", "custom.json")
    clear_settings_cache()

    store = AuthorizationStore()
    store.create_authorization("example.com", is_declared=True)

    assert (auth_dir / "custom.json").exists()


def test_react_adapter_uses_configured_llm(monkeypatch):
    captured = {}

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr("voss.core.llm.react_adapter.ChatOpenAI", FakeChatOpenAI)
    monkeypatch.setenv("VOSS_LLM_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("VOSS_LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("VOSS_LLM_TEMPERATURE", "0.4")
    monkeypatch.setenv("VOSS_LLM_TIMEOUT_SECONDS", "12")
    clear_settings_cache()

    adapter = VossReActAdapter()
    _ = adapter.llm

    assert captured["model"] == "gpt-4o-mini"
    assert captured["base_url"] == "https://example.invalid/v1"
    assert captured["temperature"] == 0.4
    assert captured["timeout"] == 12
