from __future__ import annotations

import asyncio
import logging

import aiohttp

from proxy_pool.collectors.base import BaseCollector
from proxy_pool.collectors.sources import ALL_COLLECTOR_CLASSES
from proxy_pool.models import Proxy
from proxy_pool.utils.http import build_session
from proxy_pool.utils.parse import dedupe_proxies, filter_by_protocols, gather_limited

logger = logging.getLogger(__name__)


def list_source_names() -> list[str]:
    return [cls.name for cls in ALL_COLLECTOR_CLASSES]


class CollectorManager:
    def __init__(
        self,
        *,
        sources: list[str] | None = None,
        timeout: float = 20,
        concurrency: int = 8,
        protocols: list[str] | None = None,
    ) -> None:
        self.sources = {s.lower() for s in sources} if sources else set()
        self.timeout = timeout
        self.concurrency = concurrency
        self.protocols = protocols

    def _build_collectors(self, session: aiohttp.ClientSession) -> list[BaseCollector]:
        collectors: list[BaseCollector] = []
        for cls in ALL_COLLECTOR_CLASSES:
            if self.sources and cls.name.lower() not in self.sources:
                continue
            collectors.append(cls(session=session, timeout=self.timeout))
        return collectors

    async def collect(self) -> list[Proxy]:
        async with build_session(timeout=self.timeout) as session:
            collectors = self._build_collectors(session)
            if not collectors:
                logger.warning("没有匹配的采集源，可用源: %s", ", ".join(list_source_names()))
                return []

            logger.info("开始采集，启用源: %s", ", ".join(c.name for c in collectors))
            outcomes = await gather_limited(
                (c.safe_collect() for c in collectors),
                limit=self.concurrency,
            )

        merged: list[Proxy] = []
        for outcome in outcomes:
            if isinstance(outcome, Exception):
                logger.warning("采集任务异常: %s", outcome)
                continue
            merged.extend(outcome)

        unique = dedupe_proxies(merged)
        filtered = filter_by_protocols(unique, self.protocols)
        logger.info("采集完成: 原始 %d，去重后 %d，协议过滤后 %d", len(merged), len(unique), len(filtered))
        return filtered


async def collect_proxies(**kwargs) -> list[Proxy]:
    return await CollectorManager(**kwargs).collect()


def collect_proxies_sync(**kwargs) -> list[Proxy]:
    return asyncio.run(collect_proxies(**kwargs))
