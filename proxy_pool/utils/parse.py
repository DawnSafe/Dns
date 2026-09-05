from __future__ import annotations

import asyncio
import re
from typing import Iterable

from proxy_pool.models import Proxy, ProxyProtocol

_IP_PORT_RE = re.compile(
    r"(?P<host>(?:\d{1,3}\.){3}\d{1,3})"
    r"[:\s]+"
    r"(?P<port>\d{2,5})"
)

_URL_RE = re.compile(
    r"(?P<proto>https?|socks4|socks5)://"
    r"(?:(?P<user>[^:@\s]+):(?P<password>[^@\s]+)@)?"
    r"(?P<host>(?:\d{1,3}\.){3}\d{1,3})"
    r":(?P<port>\d{2,5})",
    re.IGNORECASE,
)


def is_valid_ip(host: str) -> bool:
    parts = host.split(".")
    if len(parts) != 4:
        return False
    try:
        return all(0 <= int(p) <= 255 for p in parts)
    except ValueError:
        return False


def is_valid_port(port: int) -> bool:
    return 1 <= int(port) <= 65535


def parse_proxies_from_text(
    text: str,
    *,
    default_protocol: ProxyProtocol = ProxyProtocol.HTTP,
    source: str = "",
) -> list[Proxy]:
    found: dict[str, Proxy] = {}
    url_addresses: set[str] = set()

    for match in _URL_RE.finditer(text):
        host = match.group("host")
        port = int(match.group("port"))
        if not is_valid_ip(host) or not is_valid_port(port):
            continue
        proto = ProxyProtocol(match.group("proto").lower())
        proxy = Proxy(
            host=host,
            port=port,
            protocol=proto,
            source=source,
            username=match.group("user"),
            password=match.group("password"),
        )
        found[proxy.key] = proxy
        url_addresses.add(proxy.address)

    for match in _IP_PORT_RE.finditer(text):
        host = match.group("host")
        port = int(match.group("port"))
        if not is_valid_ip(host) or not is_valid_port(port):
            continue
        address = f"{host}:{port}"
        # 已由 URL 解析出的地址不再用默认协议重复添加
        if address in url_addresses:
            continue
        proxy = Proxy(host=host, port=port, protocol=default_protocol, source=source)
        found.setdefault(proxy.key, proxy)

    return list(found.values())


def dedupe_proxies(proxies: Iterable[Proxy]) -> list[Proxy]:
    unique: dict[str, Proxy] = {}
    for proxy in proxies:
        existing = unique.get(proxy.key)
        if existing is None:
            unique[proxy.key] = proxy
            continue
        # 合并来源信息
        sources = {s for s in (existing.source, proxy.source) if s}
        existing.source = ",".join(sorted(sources))
        if not existing.country and proxy.country:
            existing.country = proxy.country
        if not existing.anonymity and proxy.anonymity:
            existing.anonymity = proxy.anonymity
    return list(unique.values())


def filter_by_protocols(
    proxies: Iterable[Proxy], protocols: Iterable[str] | None
) -> list[Proxy]:
    if not protocols:
        return list(proxies)
    allowed = {p.lower() for p in protocols}
    return [p for p in proxies if p.protocol.value in allowed]


async def gather_limited(
    coros: Iterable,
    *,
    limit: int,
) -> list:
    semaphore = asyncio.Semaphore(max(1, limit))

    async def _wrap(coro):
        async with semaphore:
            return await coro

    return await asyncio.gather(*(_wrap(c) for c in coros), return_exceptions=True)
