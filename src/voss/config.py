# -*- coding: utf-8 -*-
"""
VOSS configuration loading and management.

Configuration priority, low to high:
defaults < project voss.yaml < user config < VOSS_CONFIG < environment < explicit path.
"""

from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional, get_args, get_origin

import yaml
from pydantic import BaseModel, ConfigDict, Field

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROJECT_CONFIG_NAME = "voss.yaml"
USER_CONFIG_NAME = "config.yaml"
LEGACY_USER_CONFIG_NAME = "voss.yaml"

SENSITIVE_KEYWORDS = ("api_key", "token", "secret", "password")


class StorageSettings(BaseModel):
    """Runtime storage configuration."""

    auth_dir: str = "data"
    auth_file: str = "authorizations.json"

    model_config = ConfigDict(extra="ignore")


class HaderSettings(BaseModel):
    """hader interactive session configuration."""

    max_history_messages: int = 20
    default_once: bool = False
    prompt_style: str = "rich"

    model_config = ConfigDict(extra="ignore")


class LLMSettings(BaseModel):
    """LLM configuration."""

    provider: str = "openai"
    model: str = "gpt-4o"
    base_url: Optional[str] = None
    temperature: float = 0.2
    timeout_seconds: int = 60
    api_key: Optional[str] = None

    model_config = ConfigDict(extra="ignore")


class ToolSettings(BaseModel):
    """Tool execution policy configuration."""

    confirm_policy: str = "auto"
    allowed_roots: list[str] = Field(default_factory=list)
    whitelist: list[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="ignore")


class SearchSettings(BaseModel):
    """Web search and fetch tool configuration."""

    provider: str = "serpapi"
    engine: str = "google"
    hl: str = "zh-cn"
    gl: str = "cn"
    num: int = 10
    timeout_seconds: int = 10
    cache_ttl_seconds: int = 300
    api_key: Optional[str] = None

    model_config = ConfigDict(extra="ignore")


class ExtensionSettings(BaseModel):
    """Extension discovery and enablement configuration."""

    enabled: list[str] = Field(default_factory=list)
    search_paths: list[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="ignore")


class AppSettings(BaseModel):
    """Application-level configuration."""

    brand_name: str = "工珮 VOSS"
    language: str = "zh-CN"

    model_config = ConfigDict(extra="ignore")


class VossSettings(BaseModel):
    """Root VOSS configuration."""

    version: int = 1
    app: AppSettings = Field(default_factory=AppSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    hader: HaderSettings = Field(default_factory=HaderSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    tools: ToolSettings = Field(default_factory=ToolSettings)
    search: SearchSettings = Field(default_factory=SearchSettings)
    extensions: ExtensionSettings = Field(default_factory=ExtensionSettings)

    model_config = ConfigDict(extra="ignore")


SECTION_MODELS: dict[str, type[BaseModel]] = {
    "app": AppSettings,
    "storage": StorageSettings,
    "hader": HaderSettings,
    "llm": LLMSettings,
    "tools": ToolSettings,
    "search": SearchSettings,
    "extensions": ExtensionSettings,
}


def default_config_dict() -> dict[str, Any]:
    """Return the default configuration as a plain dictionary."""
    return VossSettings().model_dump()


def example_config_dict() -> dict[str, Any]:
    """Return a documented example configuration without secrets."""
    return {
        "version": 1,
        "app": {"brand_name": "工珮 VOSS", "language": "zh-CN"},
        "storage": {"auth_dir": "data", "auth_file": "authorizations.json"},
        "hader": {"max_history_messages": 20, "default_once": False, "prompt_style": "rich"},
        "llm": {
            "provider": "openai",
            "model": "gpt-4o",
            "base_url": None,
            "temperature": 0.2,
            "timeout_seconds": 60,
        },
        "tools": {"confirm_policy": "auto", "allowed_roots": [], "whitelist": []},
        "search": {
            "provider": "serpapi",
            "engine": "google",
            "hl": "zh-cn",
            "gl": "cn",
            "num": 10,
            "timeout_seconds": 10,
            "cache_ttl_seconds": 300,
        },
        "extensions": {"enabled": [], "search_paths": []},
    }


def get_project_config_path() -> Path:
    """Return the project-level configuration path."""
    return PROJECT_ROOT / PROJECT_CONFIG_NAME


def get_user_config_path() -> Path:
    """Return the canonical user configuration path."""
    if sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "voss" / USER_CONFIG_NAME
    xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_config_home) if xdg_config_home else Path.home() / ".config"
    return base / "voss" / USER_CONFIG_NAME


def get_legacy_user_config_path() -> Path:
    """Return the legacy user configuration path kept for backward compatibility."""
    return Path.home() / ".voss" / LEGACY_USER_CONFIG_NAME


def load_yaml_config(config_path: Path) -> dict[str, Any]:
    """Load a YAML config file, returning an empty dict for missing or empty files."""
    if not config_path.exists():
        return {}
    with open(config_path, encoding="utf-8") as file:
        content = yaml.safe_load(file)
    return content if isinstance(content, dict) else {}


def write_yaml_config(config_path: Path, data: dict[str, Any], overwrite: bool = False) -> None:
    """Write YAML config data, creating parent directories and refusing overwrite by default."""
    if config_path.exists() and not overwrite:
        raise FileExistsError(f"配置文件已存在: {config_path}")
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as file:
        yaml.safe_dump(data, file, allow_unicode=True, sort_keys=False)


def merge_configs(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Deep-merge two config dictionaries."""
    result = dict(base)
    for key, value in override.items():
        existing = result.get(key)
        if isinstance(existing, dict) and isinstance(value, dict):
            result[key] = merge_configs(existing, value)
        else:
            result[key] = value
    return result


def _annotation_accepts_list(annotation: Any) -> bool:
    origin = get_origin(annotation)
    return origin in {list, tuple, set} or annotation in {list, tuple, set}


def _coerce_env_value(raw_value: str, current_value: Any, annotation: Any = Any) -> Any:
    """Coerce environment strings into bool, number, list, or string values."""
    if _annotation_accepts_list(annotation) or isinstance(current_value, list):
        stripped = raw_value.strip()
        if not stripped:
            return []
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if not isinstance(parsed, list):
                raise ValueError("列表环境变量必须解析为 JSON array")
            return parsed
        return [item.strip() for item in stripped.split(",") if item.strip()]

    if isinstance(current_value, bool) or annotation is bool:
        lowered = raw_value.strip().lower()
        if lowered in {"1", "true", "yes", "y", "on"}:
            return True
        if lowered in {"0", "false", "no", "n", "off"}:
            return False
        raise ValueError(f"无法解析布尔环境变量值: {raw_value}")

    if isinstance(current_value, int) and not isinstance(current_value, bool) or annotation is int:
        return int(raw_value)

    if isinstance(current_value, float) or annotation is float:
        return float(raw_value)

    return raw_value


def _environment_config(raw_config: dict[str, Any]) -> dict[str, Any]:
    env_config: dict[str, Any] = {}

    if "VOSS_VERSION" in os.environ:
        env_config["version"] = int(os.environ["VOSS_VERSION"])

    for section, model_cls in SECTION_MODELS.items():
        prefix = f"VOSS_{section.upper()}_"
        section_config: dict[str, Any] = {}
        section_current = raw_config.get(section, {})

        for env_key, raw_value in os.environ.items():
            if not env_key.startswith(prefix):
                continue
            field_name = env_key.removeprefix(prefix).lower()
            if field_name not in model_cls.model_fields:
                continue
            field_info = model_cls.model_fields[field_name]
            current_value = section_current.get(field_name, field_info.default)
            if current_value is None:
                current_value = field_info.default
            section_config[field_name] = _coerce_env_value(
                raw_value,
                current_value,
                field_info.annotation,
            )

        if section_config:
            env_config[section] = section_config

    return env_config


def _build_settings(raw: dict[str, Any]) -> VossSettings:
    return VossSettings.model_validate(raw)


def load_settings(config_path: Optional[str] = None) -> VossSettings:
    """Load merged VOSS settings."""
    raw_config = default_config_dict()

    raw_config = merge_configs(raw_config, load_yaml_config(get_project_config_path()))

    legacy_user_path = get_legacy_user_config_path()
    if legacy_user_path.exists():
        raw_config = merge_configs(raw_config, load_yaml_config(legacy_user_path))

    raw_config = merge_configs(raw_config, load_yaml_config(get_user_config_path()))

    env_config_path = os.environ.get("VOSS_CONFIG")
    if env_config_path:
        raw_config = merge_configs(raw_config, load_yaml_config(Path(env_config_path)))

    raw_config = merge_configs(raw_config, _environment_config(raw_config))

    if config_path:
        raw_config = merge_configs(raw_config, load_yaml_config(Path(config_path)))

    return _build_settings(raw_config)


@lru_cache(maxsize=1)
def get_settings() -> VossSettings:
    """Return cached global settings."""
    return load_settings()


def clear_settings_cache() -> None:
    """Clear the cached global settings."""
    get_settings.cache_clear()


def safe_dump_settings(settings: Optional[VossSettings] = None) -> dict[str, Any]:
    """Dump settings while masking sensitive keys."""
    data = (settings or get_settings()).model_dump()

    def mask(value: Any, key: str = "") -> Any:
        if isinstance(value, dict):
            return {item_key: mask(item_value, item_key) for item_key, item_value in value.items()}
        if any(keyword in key.lower() for keyword in SENSITIVE_KEYWORDS):
            return None if value in {None, ""} else "********"
        if isinstance(value, list):
            return [mask(item) for item in value]
        return value

    return mask(data)


def init_config(config_path: Path, overwrite: bool = False) -> None:
    """Create an example config file."""
    write_yaml_config(config_path, example_config_dict(), overwrite=overwrite)


def load_user_config() -> dict[str, Any]:
    """Load the canonical user config file."""
    return load_yaml_config(get_user_config_path())


def write_user_config(data: dict[str, Any]) -> None:
    """Write the canonical user config file."""
    write_yaml_config(get_user_config_path(), data, overwrite=True)


def set_extension_enabled(name: str, enabled: bool) -> dict[str, Any]:
    """Enable or disable an extension in the user config file."""
    if not name or not name.strip():
        raise ValueError("扩展名称不能为空")

    config = load_user_config()
    extensions = config.setdefault("extensions", {})
    enabled_extensions = extensions.setdefault("enabled", [])
    if not isinstance(enabled_extensions, list):
        enabled_extensions = []
        extensions["enabled"] = enabled_extensions

    name = name.strip()
    if enabled and name not in enabled_extensions:
        enabled_extensions.append(name)
    if not enabled and name in enabled_extensions:
        enabled_extensions.remove(name)

    write_user_config(config)
    return config


__all__ = [
    "PROJECT_ROOT",
    "VossSettings",
    "LLMSettings",
    "HaderSettings",
    "ToolSettings",
    "SearchSettings",
    "StorageSettings",
    "ExtensionSettings",
    "AppSettings",
    "default_config_dict",
    "example_config_dict",
    "get_project_config_path",
    "get_user_config_path",
    "get_legacy_user_config_path",
    "load_yaml_config",
    "write_yaml_config",
    "merge_configs",
    "load_settings",
    "get_settings",
    "clear_settings_cache",
    "safe_dump_settings",
    "init_config",
    "load_user_config",
    "write_user_config",
    "set_extension_enabled",
]
