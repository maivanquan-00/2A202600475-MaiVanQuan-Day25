from __future__ import annotations

import argparse
import json
from pathlib import Path

from reliability_lab.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metrics", default="reports/metrics.json")
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--out", default="reports/final_report.md")
    args = parser.parse_args()
    metrics = json.loads(Path(args.metrics).read_text())
    config = load_config(args.config)

    config_rows = [
        ("failure_threshold", config.circuit_breaker.failure_threshold),
        ("reset_timeout_seconds", config.circuit_breaker.reset_timeout_seconds),
        ("success_threshold", config.circuit_breaker.success_threshold),
        ("cache TTL", f"{config.cache.ttl_seconds}s"),
        ("similarity_threshold", config.cache.similarity_threshold),
        ("load_test requests", config.load_test.requests),
    ]

    scenario_rows = list(metrics.get("scenarios", {}).items())

    lines = [
        "# Day 10 Reliability Final Report",
        "",
        "## Metrics Summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
    ]
    for key, value in metrics.items():
        if key == "scenarios":
            continue
        lines.append(f"| {key} | {value} |")
    lines += [
        "",
        "## Configuration",
        "",
        "| Setting | Value |",
        "|---|---:|",
    ]
    for key, value in config_rows:
        lines.append(f"| {key} | {value} |")
    lines += ["", "## Chaos Scenarios", "", "| Scenario | Status |", "|---|---|"]
    for key, value in scenario_rows:
        lines.append(f"| {key} | {value} |")
    lines += [
        "",
        "## Analysis",
        "",
        (
            "The primary fallback path works, but the timeout-heavy scenario still produces some static "
            "fallbacks, which keeps the fallback success rate below the target. The cache delivers clear "
            "latency and cost savings, and the false-hit guardrail protects against year-mismatch prompts. "
            "Before production, I would tune the failover policy, verify the Redis-backed cache path under "
            "Docker, and add a measured recovery-time signal from a successful half-open probe."
        ),
    ]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(lines))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
