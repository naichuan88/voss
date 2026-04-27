# -*- coding: utf-8 -*-
"""
Configuration loading and CLI tests.
"""

import yaml
from typer.testing import CliRunner

from voss.config import (
    clear_settings_cache,
    get_user_config_path,
    load_settings,
    safe_dump_settings,
)


def isolate_config_files(monkeypatch, tmp_path):
    monkeypatch.delenv("VOSS_CONFIG", raising=False)
    monkeypatch.setattr("voss.config.get_project_config_path", lambda: tmp_path / "missing_project.yaml")
    monkeypatch.setattr("voss.config.get_user_config_path", lambda: tmp_path / "missing_user.yaml")
    monkeypatch.setattr("voss.config.get_legacy_user_config_path", lambda: tmp_path / "missing_legacy.yaml")


def test_default_settings_are_backward_compatible(monkeypatch, tmp_path):
    isolate_config_files(monkeypatch, tmp_path)
    clear_settings_cache()

    settings = load_settings(config_path="missing.yaml")

    assert settings.app.brand_name == "工珮 VOSS"
    assert settings.storage.auth_dir == "data"
    assert settings.storage.auth_file == "authorizations.json"
    assert settings.hader.max_history_messages == 20
    assert settings.llm.model == "gpt-4o"
    assert settings.llm.base_url is None
    assert settings.tools.whitelist == []
    assert settings.search.provider == "serpapi"
    assert settings.search.hl == "zh-cn"
    assert settings.search.gl == "cn"


def test_config_priority_and_env_list_parsing(tmp_path, monkeypatch):
    isolate_config_files(monkeypatch, tmp_path)
    project = tmp_path / "project.yaml"
    project.write_text(
        yaml.safe_dump(
            {
                "llm": {"model": "project-model", "temperature": 0.1},
                "tools": {"whitelist": ["project-tool"]},
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    explicit = tmp_path / "explicit.yaml"
    explicit.write_text(
        yaml.safe_dump({"llm": {"model": "explicit-model"}}, allow_unicode=True),
        encoding="utf-8",
    )

    monkeypatch.setenv("VOSS_CONFIG", str(project))
    monkeypatch.setenv("VOSS_LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("VOSS_LLM_TEMPERATURE", "0.7")
    monkeypatch.setenv("VOSS_TOOLS_WHITELIST", "nmap,whois")
    clear_settings_cache()

    settings = load_settings(config_path=str(explicit))

    assert settings.llm.model == "explicit-model"
    assert settings.llm.base_url == "https://example.invalid/v1"
    assert settings.llm.temperature == 0.7
    assert settings.tools.whitelist == ["nmap", "whois"]


def test_json_list_environment_parsing(monkeypatch, tmp_path):
    isolate_config_files(monkeypatch, tmp_path)
    monkeypatch.setenv("VOSS_TOOLS_WHITELIST", '["nmap", "whois"]')
    clear_settings_cache()

    settings = load_settings(config_path="missing.yaml")

    assert settings.tools.whitelist == ["nmap", "whois"]


def test_search_environment_parsing_and_secret_masking(monkeypatch, tmp_path):
    isolate_config_files(monkeypatch, tmp_path)
    monkeypatch.setenv("VOSS_SEARCH_API_KEY", "secret-search-key")
    monkeypatch.setenv("VOSS_SEARCH_NUM", "7")
    monkeypatch.setenv("VOSS_SEARCH_TIMEOUT_SECONDS", "15")
    clear_settings_cache()

    settings = load_settings(config_path="missing.yaml")
    dumped = safe_dump_settings(settings)

    assert settings.search.api_key == "secret-search-key"
    assert settings.search.num == 7
    assert settings.search.timeout_seconds == 15
    assert dumped["search"]["api_key"] == "********"


def test_safe_dump_masks_sensitive_fields(monkeypatch, tmp_path):
    isolate_config_files(monkeypatch, tmp_path)
    monkeypatch.setenv("VOSS_LLM_API_KEY", "secret-value")
    clear_settings_cache()

    dumped = safe_dump_settings(load_settings(config_path="missing.yaml"))

    assert dumped["llm"]["api_key"] == "********"


def test_config_cli_show_and_init(tmp_path, monkeypatch):
    monkeypatch.setenv("VOSS_LLM_API_KEY", "secret-value")
    clear_settings_cache()

    from voss.cli import app

    runner = CliRunner()
    result = runner.invoke(app, ["config", "show"])

    assert result.exit_code == 0
    assert "********" in result.output
    assert "secret-value" not in result.output

    config_path = tmp_path / "voss.yaml"
    result = runner.invoke(app, ["config", "init", "--path", str(config_path)])
    assert result.exit_code == 0
    assert config_path.exists()

    result = runner.invoke(app, ["config", "init", "--path", str(config_path)])
    assert result.exit_code == 1


def test_user_config_path_uses_appdata_on_windows(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))

    path = get_user_config_path()

    assert path == tmp_path / "voss" / "config.yaml"
