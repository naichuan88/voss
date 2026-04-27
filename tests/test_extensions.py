# -*- coding: utf-8 -*-
"""
Extension registry and CLI tests.
"""

import yaml
from typer.testing import CliRunner

from voss.config import clear_settings_cache
from voss.core.tool_system import tool_execution_system
from voss.extensions.registry import ExtensionRegistry, ToolRegistration, discover_extensions, load_enabled_extensions


def setup_function():
    tool_execution_system._tool_whitelist.clear()
    tool_execution_system._tool_contexts.clear()
    tool_execution_system.clear_registered_executors()


def test_discover_extensions_from_search_path_without_loading(tmp_path, monkeypatch):
    ext_dir = tmp_path / "exts"
    ext_dir.mkdir()
    extension_file = ext_dir / "sample_ext.py"
    marker = tmp_path / "loaded.txt"
    extension_file.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('loaded')\n",
        encoding="utf-8",
    )

    config_path = tmp_path / "voss.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {"extensions": {"enabled": [], "search_paths": [str(ext_dir)]}},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("VOSS_CONFIG", str(config_path))
    clear_settings_cache()

    discovered = discover_extensions()

    assert [extension.name for extension in discovered] == ["sample_ext"]
    assert not marker.exists()


def test_enabled_extension_can_register_tool_but_not_whitelist(tmp_path, monkeypatch):
    ext_dir = tmp_path / "exts"
    ext_dir.mkdir()
    (ext_dir / "sample_ext.py").write_text(
        "\n".join(
            [
                "from voss.extensions.registry import ToolRegistration",
                "def register(registry):",
                "    registry.register_tool(ToolRegistration(",
                "        name='sample_tool',",
                "        description='sample',",
                "        executor=lambda params: 'ok'",
                "    ))",
            ]
        ),
        encoding="utf-8",
    )

    config_path = tmp_path / "voss.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {"extensions": {"enabled": ["sample_ext"], "search_paths": [str(ext_dir)]}},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("VOSS_CONFIG", str(config_path))
    clear_settings_cache()

    registry = load_enabled_extensions()

    assert "sample_tool" in registry.tools
    tool_execution_system.create_tool_context("s", asset_scope={"example.com"})
    result = tool_execution_system.execute_tool("s", "sample_tool", {})
    assert result["error"] == "工具未在白名单中"


def test_extension_registry_registers_executor_through_tool_system():
    registry = ExtensionRegistry()
    registry.register_tool(
        ToolRegistration(
            name="sample_tool",
            description="sample",
            executor=lambda params: "ok",
        )
    )
    tool_execution_system.add_tool_to_whitelist("sample_tool")
    tool_execution_system.create_tool_context("s", asset_scope={"example.com"})

    result = tool_execution_system.execute_tool("s", "sample_tool", {})

    assert result["success"] is True
    assert result["output"] == "ok"


def test_extensions_cli_list_enable_disable(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    clear_settings_cache()

    from voss.cli import app

    runner = CliRunner()
    result = runner.invoke(app, ["extensions", "list"])
    assert result.exit_code == 0
    assert "未发现扩展" in result.output

    result = runner.invoke(app, ["extensions", "enable", "sample_ext"])
    assert result.exit_code == 0
    user_config = tmp_path / "voss" / "config.yaml"
    data = yaml.safe_load(user_config.read_text(encoding="utf-8"))
    assert data["extensions"]["enabled"] == ["sample_ext"]

    result = runner.invoke(app, ["extensions", "disable", "sample_ext"])
    assert result.exit_code == 0
    data = yaml.safe_load(user_config.read_text(encoding="utf-8"))
    assert data["extensions"]["enabled"] == []
