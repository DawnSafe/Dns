from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from proxy_pool.models import ValidationResult


class ResultExporter:
    def __init__(self, directory: str | Path = "./output") -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _stamp(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    def export(
        self,
        results: list[ValidationResult],
        *,
        formats: list[str] | None = None,
        only_alive: bool = True,
        prefix: str = "proxies",
    ) -> dict[str, Path]:
        formats = formats or ["json", "txt"]
        rows = [r for r in results if r.alive] if only_alive else list(results)
        stamp = self._stamp()
        written: dict[str, Path] = {}

        if "json" in formats:
            path = self.directory / f"{prefix}_{stamp}.json"
            payload = {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "count": len(rows),
                "proxies": [r.to_dict() for r in rows],
            }
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            written["json"] = path

        if "txt" in formats:
            path = self.directory / f"{prefix}_{stamp}.txt"
            lines = [r.proxy.url for r in rows]
            path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
            written["txt"] = path

        if "csv" in formats:
            path = self.directory / f"{prefix}_{stamp}.csv"
            fieldnames = [
                "protocol",
                "host",
                "port",
                "url",
                "alive",
                "latency_ms",
                "status_code",
                "exit_ip",
                "source",
                "country",
                "anonymity",
                "error",
                "checked_at",
            ]
            with path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=fieldnames)
                writer.writeheader()
                for result in rows:
                    data = result.to_dict()
                    writer.writerow({k: data.get(k, "") for k in fieldnames})
            written["csv"] = path

        # 始终写一份 latest 软链接式副本（直接覆盖文件，跨平台更稳）
        if "txt" in written:
            latest = self.directory / f"{prefix}_latest.txt"
            latest.write_text(written["txt"].read_text(encoding="utf-8"), encoding="utf-8")
            written["latest_txt"] = latest
        if "json" in written:
            latest = self.directory / f"{prefix}_latest.json"
            latest.write_text(written["json"].read_text(encoding="utf-8"), encoding="utf-8")
            written["latest_json"] = latest

        return written
