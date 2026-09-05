from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable

from proxy_pool.collectors import CollectorManager
from proxy_pool.models import ValidationResult
from proxy_pool.storage import ResultExporter
from proxy_pool.validators import ProxyValidator

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    collected: int
    validated: int
    alive: int
    results: list[ValidationResult]
    output_files: dict[str, Any]


async def run_pipeline(
    config: dict[str, Any],
    *,
    skip_validate: bool = False,
    limit: int | None = None,
    on_progress: Callable[[int, int, ValidationResult], None] | None = None,
) -> PipelineResult:
    collect_cfg = config.get("collect", {})
    validate_cfg = config.get("validate", {})
    output_cfg = config.get("output", {})

    manager = CollectorManager(
        sources=collect_cfg.get("sources") or None,
        timeout=float(collect_cfg.get("timeout", 20)),
        concurrency=int(collect_cfg.get("concurrency", 8)),
        protocols=validate_cfg.get("protocols") or None,
    )
    proxies = await manager.collect()
    if limit is not None and limit > 0:
        proxies = proxies[:limit]

    if skip_validate:
        # 构造未验证结果，仅导出原始列表
        from proxy_pool.models import ValidationResult as VR

        results = [VR(proxy=p, alive=True, latency_ms=None) for p in proxies]
        exporter = ResultExporter(output_cfg.get("directory", "./output"))
        files = exporter.export(
            results,
            formats=output_cfg.get("formats") or ["json", "txt"],
            only_alive=False,
            prefix="proxies_raw",
        )
        return PipelineResult(
            collected=len(proxies),
            validated=0,
            alive=len(proxies),
            results=results,
            output_files=files,
        )

    success_status = validate_cfg.get("success_status") or [200, 299]
    if len(success_status) != 2:
        success_status = [200, 299]

    validator = ProxyValidator(
        test_urls=validate_cfg.get("test_urls"),
        timeout=float(validate_cfg.get("timeout", 12)),
        concurrency=int(validate_cfg.get("concurrency", 50)),
        success_status=(int(success_status[0]), int(success_status[1])),
        on_progress=on_progress,
    )
    results = await validator.validate(proxies)
    alive = sum(1 for r in results if r.alive)

    exporter = ResultExporter(output_cfg.get("directory", "./output"))
    files = exporter.export(
        results,
        formats=output_cfg.get("formats") or ["json", "txt", "csv"],
        only_alive=bool(output_cfg.get("only_alive", True)),
        prefix="proxies",
    )

    return PipelineResult(
        collected=len(proxies),
        validated=len(results),
        alive=alive,
        results=results,
        output_files=files,
    )
