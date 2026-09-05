from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG: dict[str, Any] = {
    "collect": {
        "sources": [],
        "timeout": 20,
        "concurrency": 8,
    },
    "validate": {
        "test_urls": [
            "https://httpbin.org/ip",
            "http://httpbin.org/ip",
        ],
        "timeout": 12,
        "concurrency": 50,
        "protocols": ["http", "https", "socks4", "socks5"],
        "success_status": [200, 299],
    },
    "output": {
        "directory": "./output",
        "formats": ["json", "txt", "csv"],
        "only_alive": True,
    },
    "logging": {
        "level": "INFO",
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    config = deepcopy(DEFAULT_CONFIG)
    if path is None:
        return config
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise FileNotFoundError(f"配置文件不存在: {cfg_path}")
    with cfg_path.open("r", encoding="utf-8") as fh:
        loaded = yaml.safe_load(fh) or {}
    if not isinstance(loaded, dict):
        raise ValueError("配置文件根节点必须是映射对象")
    return _deep_merge(config, loaded)
