# -*- coding: utf-8 -*-
"""Extension discovery and registration for VOSS."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from voss.config import VossSettings, get_settings
from voss.core.tool_system import ToolExecutor, tool_execution_system

ENTRY_POINT_GROUP = "voss.extensions"


@dataclass(frozen=True)
class ExtensionInfo:
    """Metadata about an extension without necessarily loading it."""

    name: str
    version: str = "unknown"
    source: str = "unknown"
    enabled: bool = False
    loaded: bool = False


@dataclass(frozen=True)
class ToolRegistration:
    """Tool registration contributed by an extension."""

    name: str
    description: str
    executor: ToolExecutor


@dataclass
class ExtensionRegistry:
    """Registry exposed to enabled extensions."""

    tools: dict[str, ToolRegistration] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def register_tool(self, registration: ToolRegistration) -> None:
        """Register a tool executor without whitelisting it."""
        if not registration.name:
            raise ValueError("工具名称不能为空")
        self.tools[registration.name] = registration
        tool_execution_system.register_tool_executor(registration.name, registration.executor)

    def register_metadata(self, key: str, value: Any) -> None:
        """Register extension metadata."""
        if not key:
            raise ValueError("metadata key 不能为空")
        self.metadata[key] = value


def _entry_points() -> Iterable[metadata.EntryPoint]:
    entry_points = metadata.entry_points()
    if hasattr(entry_points, "select"):
        return entry_points.select(group=ENTRY_POINT_GROUP)
    return entry_points.get(ENTRY_POINT_GROUP, [])


def _discover_entry_point_extensions(enabled: set[str]) -> list[ExtensionInfo]:
    infos: list[ExtensionInfo] = []
    for entry_point in _entry_points():
        dist = getattr(entry_point, "dist", None)
        version = getattr(dist, "version", "unknown")
        infos.append(
            ExtensionInfo(
                name=entry_point.name,
                version=version,
                source=f"entry_point:{entry_point.value}",
                enabled=entry_point.name in enabled,
            )
        )
    return infos


def _discover_path_extensions(search_paths: list[str], enabled: set[str]) -> list[ExtensionInfo]:
    infos: list[ExtensionInfo] = []
    for raw_path in search_paths:
        path = Path(raw_path).expanduser()
        if not path.exists() or not path.is_dir():
            continue
        for child in path.iterdir():
            if child.name.startswith("_"):
                continue
            if child.is_file() and child.suffix == ".py":
                name = child.stem
                source = str(child)
            elif child.is_dir() and (child / "__init__.py").exists():
                name = child.name
                source = str(child)
            else:
                continue
            infos.append(
                ExtensionInfo(
                    name=name,
                    source=f"path:{source}",
                    enabled=name in enabled,
                )
            )
    return infos


def discover_extensions(settings: Optional[VossSettings] = None) -> list[ExtensionInfo]:
    """Discover available extensions without loading untrusted code."""
    settings = settings or get_settings()
    enabled = set(settings.extensions.enabled)
    infos = _discover_entry_point_extensions(enabled)
    infos.extend(_discover_path_extensions(settings.extensions.search_paths, enabled))

    deduped: dict[str, ExtensionInfo] = {}
    for info in infos:
        deduped.setdefault(info.name, info)
    return list(deduped.values())


def _load_entry_point(name: str) -> Any:
    for entry_point in _entry_points():
        if entry_point.name == name:
            return entry_point.load()
    raise ImportError(f"未找到 entry point 扩展: {name}")


def _load_from_search_paths(name: str, search_paths: list[str]) -> Any:
    for raw_path in search_paths:
        path = Path(raw_path).expanduser()
        module_file = path / f"{name}.py"
        package_init = path / name / "__init__.py"
        if module_file.exists():
            spec = importlib.util.spec_from_file_location(f"voss_ext_{name}", module_file)
        elif package_init.exists():
            spec = importlib.util.spec_from_file_location(
                f"voss_ext_{name}",
                package_init,
                submodule_search_locations=[str(package_init.parent)],
            )
        else:
            continue
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module
    raise ImportError(f"未找到路径扩展: {name}")


def _load_extension_object(name: str, settings: VossSettings) -> Any:
    try:
        return _load_entry_point(name)
    except ImportError:
        return _load_from_search_paths(name, settings.extensions.search_paths)


def _register_extension(extension: Any, registry: ExtensionRegistry) -> None:
    register = getattr(extension, "register", None)
    if register is None and callable(extension):
        register = extension
    if register is None or not callable(register):
        raise TypeError("扩展必须提供 register(registry) 函数")
    register(registry)


def load_enabled_extensions(settings: Optional[VossSettings] = None) -> ExtensionRegistry:
    """Load explicitly enabled extensions and return their registry."""
    settings = settings or get_settings()
    registry = ExtensionRegistry()
    for name in settings.extensions.enabled:
        extension = _load_extension_object(name, settings)
        _register_extension(extension, registry)
    return registry
