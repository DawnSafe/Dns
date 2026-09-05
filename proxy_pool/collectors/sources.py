from __future__ import annotations

import logging
from typing import Any

from proxy_pool.collectors.base import BaseCollector
from proxy_pool.models import Proxy, ProxyProtocol
from proxy_pool.utils.http import fetch_json, fetch_text
from proxy_pool.utils.parse import is_valid_ip, is_valid_port, parse_proxies_from_text

logger = logging.getLogger(__name__)


def _proto_from_str(value: str | None, default: ProxyProtocol = ProxyProtocol.HTTP) -> ProxyProtocol:
    if not value:
        return default
    value = value.lower().strip()
    mapping = {
        "http": ProxyProtocol.HTTP,
        "https": ProxyProtocol.HTTPS,
        "socks4": ProxyProtocol.SOCKS4,
        "socks5": ProxyProtocol.SOCKS5,
        "socks5h": ProxyProtocol.SOCKS5,
    }
    return mapping.get(value, default)


class ProxyScrapeCollector(BaseCollector):
    name = "proxyscrape"

    async def collect(self) -> list[Proxy]:
        urls = {
            ProxyProtocol.HTTP: (
                "https://api.proxyscrape.com/v2/?request=displayproxies"
                "&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all"
            ),
            ProxyProtocol.SOCKS4: (
                "https://api.proxyscrape.com/v2/?request=displayproxies"
                "&protocol=socks4&timeout=10000&country=all"
            ),
            ProxyProtocol.SOCKS5: (
                "https://api.proxyscrape.com/v2/?request=displayproxies"
                "&protocol=socks5&timeout=10000&country=all"
            ),
        }
        results: list[Proxy] = []
        for protocol, url in urls.items():
            text = await fetch_text(self.session, url)
            results.extend(
                parse_proxies_from_text(text, default_protocol=protocol, source=self.name)
            )
        return results


class ProxyListDownloadCollector(BaseCollector):
    name = "proxy_list_download"

    async def collect(self) -> list[Proxy]:
        base = "https://www.proxy-list.download/api/v1/get?type={}"
        results: list[Proxy] = []
        for proto in (ProxyProtocol.HTTP, ProxyProtocol.HTTPS, ProxyProtocol.SOCKS4, ProxyProtocol.SOCKS5):
            text = await fetch_text(self.session, base.format(proto.value))
            results.extend(
                parse_proxies_from_text(text, default_protocol=proto, source=self.name)
            )
        return results


class GeoNodeCollector(BaseCollector):
    name = "geonode"

    async def collect(self) -> list[Proxy]:
        results: list[Proxy] = []
        for page in range(1, 6):
            url = (
                "https://proxylist.geonode.com/api/proxy-list"
                f"?limit=500&page={page}&sort_by=lastChecked&sort_type=desc"
            )
            data = await fetch_json(self.session, url)
            items = data.get("data") if isinstance(data, dict) else None
            if not items:
                break
            for item in items:
                host = str(item.get("ip", "")).strip()
                port = item.get("port")
                if not host or port is None:
                    continue
                try:
                    port = int(port)
                except (TypeError, ValueError):
                    continue
                if not is_valid_ip(host) or not is_valid_port(port):
                    continue
                protocols = item.get("protocols") or ["http"]
                country = ""
                if isinstance(item.get("country"), str):
                    country = item["country"]
                anonymity = str(item.get("anonymityLevel") or "")
                for p in protocols:
                    results.append(
                        Proxy(
                            host=host,
                            port=port,
                            protocol=_proto_from_str(p),
                            source=self.name,
                            country=country,
                            anonymity=anonymity,
                        )
                    )
        return results


class OpenProxyListCollector(BaseCollector):
    """从 openproxylist 等纯文本 API 拉取。"""

    name = "openproxylist"

    URLS = (
        ("https://api.openproxylist.xyz/http.txt", ProxyProtocol.HTTP),
        ("https://api.openproxylist.xyz/socks4.txt", ProxyProtocol.SOCKS4),
        ("https://api.openproxylist.xyz/socks5.txt", ProxyProtocol.SOCKS5),
    )

    async def collect(self) -> list[Proxy]:
        results: list[Proxy] = []
        for url, protocol in self.URLS:
            try:
                text = await fetch_text(self.session, url)
            except Exception as exc:  # noqa: BLE001
                logger.debug("[%s] %s 失败: %s", self.name, url, exc)
                continue
            results.extend(
                parse_proxies_from_text(text, default_protocol=protocol, source=self.name)
            )
        return results


class ProxyNovaLikeJsonCollector(BaseCollector):
    """兼容若干返回 JSON 数组的公共源。"""

    name = "json_sources"

    URLS = (
        "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt",
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/http.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/https.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks4.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks5.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-http.txt",
        "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-https.txt",
        "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-socks4.txt",
        "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-socks5.txt",
    )

    def _guess_protocol(self, url: str) -> ProxyProtocol:
        lower = url.lower()
        if "socks5" in lower:
            return ProxyProtocol.SOCKS5
        if "socks4" in lower:
            return ProxyProtocol.SOCKS4
        if "https" in lower:
            return ProxyProtocol.HTTPS
        return ProxyProtocol.HTTP

    async def collect(self) -> list[Proxy]:
        results: list[Proxy] = []
        for url in self.URLS:
            try:
                text = await fetch_text(self.session, url)
            except Exception as exc:  # noqa: BLE001
                logger.debug("[%s] %s 失败: %s", self.name, url, exc)
                continue
            protocol = self._guess_protocol(url)
            results.extend(
                parse_proxies_from_text(
                    text, default_protocol=protocol, source=f"{self.name}:{url.split('/')[-1]}"
                )
            )
        return results


class FreeProxyWorldCollector(BaseCollector):
    """解析部分站点返回的简单 JSON。"""

    name = "proxy_scrape_json"

    async def collect(self) -> list[Proxy]:
        # ProxyScrape JSON 格式备用
        url = (
            "https://api.proxyscrape.com/v4/free-proxy-list/get"
            "?request=display_proxies&protocol=all&proxy_format=protocolipport"
            "&format=json&timeout=20000"
        )
        try:
            data: Any = await fetch_json(self.session, url)
        except Exception:
            return []

        results: list[Proxy] = []
        proxies = data.get("proxies") if isinstance(data, dict) else data
        if not isinstance(proxies, list):
            return []
        for item in proxies:
            if isinstance(item, str):
                results.extend(
                    parse_proxies_from_text(item, source=self.name)
                )
                continue
            if not isinstance(item, dict):
                continue
            host = str(item.get("ip") or item.get("host") or "").strip()
            port = item.get("port")
            protocol = _proto_from_str(
                item.get("protocol") or item.get("type") or "http"
            )
            if not host or port is None:
                # 尝试 proxy 字段如 http://1.2.3.4:80
                raw = item.get("proxy") or item.get("url")
                if isinstance(raw, str):
                    results.extend(parse_proxies_from_text(raw, source=self.name))
                continue
            try:
                port = int(port)
            except (TypeError, ValueError):
                continue
            if not is_valid_ip(host) or not is_valid_port(port):
                continue
            country = ""
            if isinstance(item.get("country"), str):
                country = item["country"]
            elif isinstance(item.get("ip_data"), dict):
                country = str(item["ip_data"].get("country") or "")
            results.append(
                Proxy(
                    host=host,
                    port=port,
                    protocol=protocol,
                    source=self.name,
                    country=country,
                )
            )
        return results


ALL_COLLECTOR_CLASSES: list[type[BaseCollector]] = [
    ProxyScrapeCollector,
    ProxyListDownloadCollector,
    GeoNodeCollector,
    OpenProxyListCollector,
    ProxyNovaLikeJsonCollector,
    FreeProxyWorldCollector,
]
