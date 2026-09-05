from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Callable

import aiohttp
from aiohttp_socks import ProxyConnector

from proxy_pool.models import Proxy, ProxyProtocol, ValidationResult

logger = logging.getLogger(__name__)


class ProxyValidator:
    def __init__(
        self,
        *,
        test_urls: list[str] | None = None,
        timeout: float = 12,
        concurrency: int = 50,
        success_status: tuple[int, int] = (200, 299),
        on_progress: Callable[[int, int, ValidationResult], None] | None = None,
    ) -> None:
        self.test_urls = test_urls or [
            "https://httpbin.org/ip",
            "http://httpbin.org/ip",
        ]
        self.timeout = timeout
        self.concurrency = max(1, concurrency)
        self.success_low, self.success_high = success_status
        self.on_progress = on_progress

    def _pick_test_url(self, proxy: Proxy) -> str:
        # HTTPS 探测优先用 https URL；SOCKS / HTTP 可用 http
        if proxy.protocol == ProxyProtocol.HTTPS:
            for url in self.test_urls:
                if url.startswith("https://"):
                    return url
        for url in self.test_urls:
            if url.startswith("http://"):
                return url
        return self.test_urls[0]

    async def _check_one(self, proxy: Proxy) -> ValidationResult:
        test_url = self._pick_test_url(proxy)
        started = time.perf_counter()
        connector: aiohttp.BaseConnector | None = None
        try:
            if proxy.protocol in (ProxyProtocol.SOCKS4, ProxyProtocol.SOCKS5):
                connector = ProxyConnector.from_url(proxy.url)
                async with aiohttp.ClientSession(
                    connector=connector,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                ) as session:
                    async with session.get(test_url) as response:
                        body = await response.text()
                        latency = (time.perf_counter() - started) * 1000
                        alive = self.success_low <= response.status <= self.success_high
                        return ValidationResult(
                            proxy=proxy,
                            alive=alive,
                            latency_ms=round(latency, 2),
                            status_code=response.status,
                            exit_ip=_extract_ip(body),
                            error=None if alive else f"unexpected status {response.status}",
                        )
            else:
                # HTTP / HTTPS 代理通过 ClientSession 的 proxy 参数
                async with aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                ) as session:
                    async with session.get(test_url, proxy=proxy.url) as response:
                        body = await response.text()
                        latency = (time.perf_counter() - started) * 1000
                        alive = self.success_low <= response.status <= self.success_high
                        return ValidationResult(
                            proxy=proxy,
                            alive=alive,
                            latency_ms=round(latency, 2),
                            status_code=response.status,
                            exit_ip=_extract_ip(body),
                            error=None if alive else f"unexpected status {response.status}",
                        )
        except Exception as exc:  # noqa: BLE001
            latency = (time.perf_counter() - started) * 1000
            return ValidationResult(
                proxy=proxy,
                alive=False,
                latency_ms=round(latency, 2),
                error=str(exc)[:200],
            )
        finally:
            if connector is not None and not connector.closed:
                await connector.close()

    async def validate(self, proxies: list[Proxy]) -> list[ValidationResult]:
        if not proxies:
            return []

        semaphore = asyncio.Semaphore(self.concurrency)
        total = len(proxies)
        done = 0
        results: list[ValidationResult] = []
        lock = asyncio.Lock()

        async def _worker(proxy: Proxy) -> ValidationResult:
            nonlocal done
            async with semaphore:
                result = await self._check_one(proxy)
            async with lock:
                done += 1
                results.append(result)
                if self.on_progress:
                    self.on_progress(done, total, result)
            return result

        logger.info("开始验证 %d 条代理，并发=%d，超时=%ss", total, self.concurrency, self.timeout)
        await asyncio.gather(*(_worker(p) for p in proxies))
        alive = sum(1 for r in results if r.alive)
        logger.info("验证完成: 存活 %d / %d (%.1f%%)", alive, total, (alive / total * 100) if total else 0)
        # 存活优先，其次延迟升序
        results.sort(key=lambda r: (not r.alive, r.latency_ms if r.latency_ms is not None else 1e9))
        return results


def _extract_ip(body: str) -> str | None:
    body = body.strip()
    try:
        data = json.loads(body)
        if isinstance(data, dict):
            for key in ("origin", "ip", "query"):
                value = data.get(key)
                if isinstance(value, str) and value:
                    return value.split(",")[0].strip()
    except json.JSONDecodeError:
        pass
    return None


async def validate_proxies(proxies: list[Proxy], **kwargs) -> list[ValidationResult]:
    return await ProxyValidator(**kwargs).validate(proxies)
