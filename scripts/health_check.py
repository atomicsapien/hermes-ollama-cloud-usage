#!/usr/bin/env python3
"""Read-only health check for the Hermes ollama-cloud-usage plugin.

Intended for the weekly cron job. Prints a compact JSON report for the agent;
exits 0 even when checks fail so the agent can explain the failure and propose
a fix. It never edits plugin files, configuration, services, or cron jobs.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPORT: dict[str, Any] = {"status": "pass", "checks": {}}


def record(name: str, ok: bool, **details: Any) -> None:
    REPORT["checks"][name] = {"ok": ok, **details}
    if not ok:
        REPORT["status"] = "fail"


def run_command(name: str, argv: list[str], timeout: int = 90) -> None:
    try:
        proc = subprocess.run(
            argv,
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        record(name, False, error=str(exc))
        return
    output = proc.stdout.strip()
    record(
        name,
        proc.returncode == 0,
        exit_code=proc.returncode,
        output=output[-2500:],
    )


def load_client():
    path = ROOT / "dashboard" / "ollama_client.py"
    spec = importlib.util.spec_from_file_location("ollama_cloud_usage_health_client", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_normalization() -> None:
    try:
        client = load_client()
        balance = client.normalize_balance(
            {
                "included": {
                    "balance_usd": 30,
                    "allowance_usd": 60,
                    "period": {"from": "2026-01-01T00:00:00Z", "until": "2026-02-01T00:00:00Z"},
                },
                "purchased": {"balance_usd": 2},
            },
            {"Plan": "pro", "Name": "test"},
        )
        usage = client.normalize_usage(
            {
                "range": "24h",
                "granularity": "hour",
                "totals": {
                    "request_count": 2,
                    "usage_usd": 1,
                    "input_tokens": 100,
                    "cached_input_tokens": 80,
                    "output_tokens": 20,
                    "groups": [
                        {
                            "model": "model-a",
                            "request_count": 2,
                            "usage_usd": 1,
                            "input_tokens": 100,
                            "cached_input_tokens": 80,
                            "output_tokens": 20,
                        }
                    ],
                },
                "buckets": [],
            },
            "24h",
        )
        ok = (
            balance["included"]["used_pct"] == 50.0
            and balance["total_available_usd"] == 32.0
            and usage["totals"]["cache_hit_pct"] == 80.0
            and usage["models"][0]["share_pct"] == 100.0
        )
        record("normalization", ok)
    except Exception as exc:
        record("normalization", False, error=f"{type(exc).__name__}: {exc}")


def check_live_api() -> None:
    try:
        client = load_client()
        client.clear_memory_cache()
        payload = client.fetch_overview(range_name="24h", force=True)
        if not payload.get("configured"):
            record("live_ollama_api", False, error=payload.get("error"))
            return
        balance = payload.get("balance") or {}
        included = balance.get("included") or {}
        usage = payload.get("usage") or {}
        totals = usage.get("totals") or {}
        ok = (
            isinstance(included.get("allowance_usd"), (int, float))
            and isinstance(included.get("remaining_usd"), (int, float))
            and bool(included.get("period_until"))
            and isinstance(usage.get("models"), list)
            and isinstance(usage.get("buckets"), list)
            and all(bool(bucket.get("timestamp")) for bucket in usage.get("buckets") or [])
            and isinstance(totals.get("request_count"), int)
            and isinstance(totals.get("usage_usd"), (int, float))
        )
        record(
            "live_ollama_api",
            ok,
            plan=balance.get("plan"),
            allowance_usd=included.get("allowance_usd"),
            remaining_usd=included.get("remaining_usd"),
            period_until=included.get("period_until"),
            models=len(usage.get("models") or []),
            buckets=len(usage.get("buckets") or []),
            requests_24h=totals.get("request_count"),
        )
    except Exception as exc:
        record("live_ollama_api", False, error=f"{type(exc).__name__}: {exc}")


def check_desktop_sync() -> None:
    source = ROOT / "desktop" / "plugin.js"
    installed = Path.home() / ".hermes" / "desktop-plugins" / "ollama-cloud-usage" / "plugin.js"
    try:
        same = installed.is_file() and installed.read_bytes() == source.read_bytes()
        record(
            "desktop_sync",
            same,
            source=str(source),
            installed=str(installed),
            installed_exists=installed.is_file(),
        )
    except OSError as exc:
        record("desktop_sync", False, error=str(exc))


def main() -> int:
    check_normalization()
    run_command(
        "regression_tests",
        [
            sys.executable,
            "-m",
            "unittest",
            "tests.test_cron_regressions",
            "tests.test_secret_routing",
            "-v",
        ],
    )
    run_command("javascript_syntax", ["node", "--check", str(ROOT / "desktop" / "plugin.js")])
    run_command("hermes_plugin_validation", ["hermes", "plugins", "validate", str(ROOT)])
    check_live_api()
    check_desktop_sync()
    print(json.dumps(REPORT, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
