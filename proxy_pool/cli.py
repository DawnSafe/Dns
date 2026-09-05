from __future__ import annotations

import asyncio
import logging
import sys

import click
from rich.console import Console
from rich.logging import RichHandler
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from rich.table import Table

from proxy_pool import __version__
from proxy_pool.collectors import list_source_names
from proxy_pool.config import load_config
from proxy_pool.pipeline import run_pipeline

console = Console()


def _setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, rich_tracebacks=True, show_path=False)],
    )


@click.group()
@click.version_option(__version__, prog_name="proxy-pool")
def main() -> None:
    """采集公开代理 IP 并验证可用性。"""


@main.command("sources")
def sources_cmd() -> None:
    """列出内置采集源。"""
    for name in list_source_names():
        console.print(f"• {name}")


@main.command("run")
@click.option("-c", "--config", "config_path", type=click.Path(exists=True), help="YAML 配置文件路径")
@click.option("--sources", default="", help="逗号分隔的采集源名称，留空=全部")
@click.option("--protocols", default="", help="逗号分隔协议: http,https,socks4,socks5")
@click.option("--concurrency", type=int, default=None, help="验证并发数")
@click.option("--timeout", type=float, default=None, help="验证超时（秒）")
@click.option("--limit", type=int, default=None, help="最多验证多少条（调试用）")
@click.option("--skip-validate", is_flag=True, help="仅采集不验证")
@click.option("--output-dir", type=click.Path(), default=None, help="结果输出目录")
@click.option("--all-results", is_flag=True, help="导出全部结果（含失效）")
def run_cmd(
    config_path: str | None,
    sources: str,
    protocols: str,
    concurrency: int | None,
    timeout: float | None,
    limit: int | None,
    skip_validate: bool,
    output_dir: str | None,
    all_results: bool,
) -> None:
    """采集 + 验证 + 导出完整流水线。"""
    config = load_config(config_path)
    _setup_logging(config.get("logging", {}).get("level", "INFO"))

    if sources.strip():
        config["collect"]["sources"] = [s.strip() for s in sources.split(",") if s.strip()]
    if protocols.strip():
        config["validate"]["protocols"] = [p.strip().lower() for p in protocols.split(",") if p.strip()]
    if concurrency is not None:
        config["validate"]["concurrency"] = concurrency
    if timeout is not None:
        config["validate"]["timeout"] = timeout
    if output_dir is not None:
        config["output"]["directory"] = output_dir
    if all_results:
        config["output"]["only_alive"] = False

    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TextColumn("{task.fields[alive]} alive"),
        console=console,
        transient=True,
    )
    task_id = None
    alive_count = {"n": 0}

    def on_progress(done: int, total: int, result) -> None:
        nonlocal task_id
        if result.alive:
            alive_count["n"] += 1
        if task_id is None:
            return
        progress.update(
            task_id,
            completed=done,
            total=total,
            alive=str(alive_count["n"]),
            description="验证代理",
        )

    async def _run():
        nonlocal task_id
        with progress:
            if not skip_validate:
                task_id = progress.add_task("验证代理", total=None, alive="0")
            return await run_pipeline(
                config,
                skip_validate=skip_validate,
                limit=limit,
                on_progress=None if skip_validate else on_progress,
            )

    result = asyncio.run(_run())

    table = Table(title="Proxy Pool 运行结果")
    table.add_column("指标")
    table.add_column("数值", justify="right")
    table.add_row("采集数量", str(result.collected))
    table.add_row("验证数量", str(result.validated))
    table.add_row("存活数量", str(result.alive))
    if result.validated:
        rate = result.alive / result.validated * 100
        table.add_row("存活率", f"{rate:.1f}%")
    console.print(table)

    if result.output_files:
        console.print("\n[bold]输出文件[/bold]")
        for kind, path in result.output_files.items():
            console.print(f"  {kind}: {path}")

    # 展示延迟最低的若干存活代理
    alive = [r for r in result.results if r.alive][:10]
    if alive:
        top = Table(title="延迟最低的存活代理 (Top 10)")
        top.add_column("URL")
        top.add_column("延迟(ms)", justify="right")
        top.add_column("出口 IP")
        top.add_column("来源")
        for item in alive:
            top.add_row(
                item.proxy.url,
                f"{item.latency_ms:.0f}" if item.latency_ms is not None else "-",
                item.exit_ip or "-",
                item.proxy.source or "-",
            )
        console.print(top)

    if result.validated and result.alive == 0:
        sys.exit(2)


@main.command("validate")
@click.argument("input_file", type=click.Path(exists=True))
@click.option("-c", "--config", "config_path", type=click.Path(exists=True))
@click.option("--concurrency", type=int, default=50)
@click.option("--timeout", type=float, default=12)
@click.option("--output-dir", type=click.Path(), default="./output")
def validate_cmd(
    input_file: str,
    config_path: str | None,
    concurrency: int,
    timeout: float,
    output_dir: str,
) -> None:
    """从文件读取代理列表并验证。"""
    from pathlib import Path

    from proxy_pool.models import ProxyProtocol
    from proxy_pool.storage import ResultExporter
    from proxy_pool.utils.parse import parse_proxies_from_text
    from proxy_pool.validators import ProxyValidator

    config = load_config(config_path)
    _setup_logging(config.get("logging", {}).get("level", "INFO"))

    text = Path(input_file).read_text(encoding="utf-8", errors="ignore")
    proxies = parse_proxies_from_text(text, default_protocol=ProxyProtocol.HTTP, source="file")
    console.print(f"从文件解析到 {len(proxies)} 条代理")

    async def _run():
        validator = ProxyValidator(
            test_urls=config.get("validate", {}).get("test_urls"),
            timeout=timeout,
            concurrency=concurrency,
        )
        return await validator.validate(proxies)

    results = asyncio.run(_run())
    alive = sum(1 for r in results if r.alive)
    files = ResultExporter(output_dir).export(results, formats=["json", "txt", "csv"], only_alive=True)
    console.print(f"存活 {alive}/{len(results)}")
    for kind, path in files.items():
        console.print(f"  {kind}: {path}")


if __name__ == "__main__":
    main()
