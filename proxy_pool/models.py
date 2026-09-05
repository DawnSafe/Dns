from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ProxyProtocol(str, Enum):
    HTTP = "http"
    HTTPS = "https"
    SOCKS4 = "socks4"
    SOCKS5 = "socks5"


@dataclass(slots=True)
class Proxy:
    host: str
    port: int
    protocol: ProxyProtocol = ProxyProtocol.HTTP
    source: str = ""
    country: str = ""
    anonymity: str = ""
    username: str | None = None
    password: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.protocol, str):
            self.protocol = ProxyProtocol(self.protocol.lower())
        self.host = self.host.strip()
        self.port = int(self.port)

    @property
    def key(self) -> str:
        return f"{self.protocol.value}://{self.host}:{self.port}"

    @property
    def address(self) -> str:
        return f"{self.host}:{self.port}"

    @property
    def url(self) -> str:
        auth = ""
        if self.username and self.password:
            auth = f"{self.username}:{self.password}@"
        return f"{self.protocol.value}://{auth}{self.host}:{self.port}"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["protocol"] = self.protocol.value
        return data


@dataclass(slots=True)
class ValidationResult:
    proxy: Proxy
    alive: bool
    latency_ms: float | None = None
    status_code: int | None = None
    error: str | None = None
    checked_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    exit_ip: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.proxy.to_dict(),
            "alive": self.alive,
            "latency_ms": self.latency_ms,
            "status_code": self.status_code,
            "error": self.error,
            "checked_at": self.checked_at,
            "exit_ip": self.exit_ip,
            "url": self.proxy.url,
        }
