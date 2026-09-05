from __future__ import annotations

from pathlib import Path

from proxy_pool.models import Proxy, ProxyProtocol, ValidationResult
from proxy_pool.storage.exporter import ResultExporter


def test_exporter_writes_files(tmp_path: Path):
    proxy = Proxy(host="1.2.3.4", port=8080, protocol=ProxyProtocol.HTTP, source="test")
    results = [
        ValidationResult(proxy=proxy, alive=True, latency_ms=120.5, status_code=200, exit_ip="1.2.3.4"),
        ValidationResult(
            proxy=Proxy(host="5.6.7.8", port=1080, protocol=ProxyProtocol.SOCKS5),
            alive=False,
            error="timeout",
        ),
    ]
    exporter = ResultExporter(tmp_path)
    files = exporter.export(results, formats=["json", "txt", "csv"], only_alive=True, prefix="proxies")

    assert files["json"].exists()
    assert files["txt"].exists()
    assert files["csv"].exists()
    txt = files["txt"].read_text(encoding="utf-8").strip().splitlines()
    assert txt == ["http://1.2.3.4:8080"]
    assert "1.2.3.4" in files["json"].read_text(encoding="utf-8")
    assert files["latest_txt"].exists()
