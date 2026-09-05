from __future__ import annotations

import logging
from abc import ABC, abstractmethod

import aiohttp

from proxy_pool.models import Proxy

logger = logging.getLogger(__name__)


class BaseCollector(ABC):
    """单个公开代理源的采集器。"""

    name: str = "base"
    enabled: bool = True

    def __init__(self, session: aiohttp.ClientSession, timeout: float = 20) -> None:
        self.session = session
        self.timeout = timeout

    @abstractmethod
    async def collect(self) -> list[Proxy]:
        raise NotImplementedError

    async def safe_collect(self) -> list[Proxy]:
        if not self.enabled:
            return []
        try:
            proxies = await self.collect()
            logger.info("[%s] 采集到 %d 条", self.name, len(proxies))
            return proxies
        except Exception as exc:  # noqa: BLE001 — 单源失败不应中断全局
            logger.warning("[%s] 采集失败: %s", self.name, exc)
            return []
