"""Back-of-envelope capacity estimates for system design interviews."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

SECONDS_PER_DAY = 86_400
UNITS = ["B", "KB", "MB", "GB", "TB", "PB", "EB"]


@dataclass
class EstimateInput:
    daily_active_users: float = 10_000_000
    writes_per_user_per_day: float = 2
    reads_per_user_per_day: float = 20
    avg_object_bytes: float = 1_000
    avg_response_bytes: float = 2_000
    retention_years: float = 5
    replication_factor: float = 3
    peak_factor: float = 3
    cache_hot_fraction: float = 0.2
    qps_per_server: float = 1_000


def human_bytes(value: float) -> str:
    value = float(value)
    for unit in UNITS:
        if abs(value) < 1000 or unit == UNITS[-1]:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1000
    return f"{value:.1f} {UNITS[-1]}"


def human_number(value: float) -> str:
    for limit, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(value) >= limit:
            return f"{value / limit:.1f}{suffix}"
    return f"{value:.1f}" if value != int(value) else str(int(value))


def estimate(params: EstimateInput) -> dict[str, Any]:
    for name, value in asdict(params).items():
        if value < 0:
            raise ValueError(f"{name} must not be negative")
    if params.qps_per_server <= 0:
        raise ValueError("qps_per_server must be positive")

    writes_per_day = params.daily_active_users * params.writes_per_user_per_day
    reads_per_day = params.daily_active_users * params.reads_per_user_per_day
    write_qps = writes_per_day / SECONDS_PER_DAY
    read_qps = reads_per_day / SECONDS_PER_DAY
    peak_qps = (write_qps + read_qps) * params.peak_factor

    storage_per_day = writes_per_day * params.avg_object_bytes
    storage_total = storage_per_day * 365 * params.retention_years
    storage_replicated = storage_total * params.replication_factor

    ingress = write_qps * params.avg_object_bytes
    egress = read_qps * params.avg_response_bytes
    # Cache the responses for the hot fraction of one day's reads.
    cache_bytes = reads_per_day * params.cache_hot_fraction * params.avg_response_bytes
    servers = max(1, -(-peak_qps // params.qps_per_server))

    numbers = {
        "writes_per_day": writes_per_day,
        "reads_per_day": reads_per_day,
        "write_qps": write_qps,
        "read_qps": read_qps,
        "peak_qps": peak_qps,
        "read_write_ratio": (read_qps / write_qps) if write_qps else None,
        "storage_per_day_bytes": storage_per_day,
        "storage_total_bytes": storage_total,
        "storage_replicated_bytes": storage_replicated,
        "ingress_bytes_per_second": ingress,
        "egress_bytes_per_second": egress,
        "cache_bytes": cache_bytes,
        "app_servers_at_peak": int(servers),
    }
    ratio = numbers["read_write_ratio"]
    summary = [
        {"label": "Writes / day", "value": human_number(writes_per_day)},
        {"label": "Reads / day", "value": human_number(reads_per_day)},
        {"label": "Average write QPS", "value": human_number(round(write_qps, 1))},
        {"label": "Average read QPS", "value": human_number(round(read_qps, 1))},
        {"label": "Peak QPS", "value": human_number(round(peak_qps, 1))},
        {"label": "Read : write", "value": f"{ratio:.0f} : 1" if ratio else "n/a"},
        {"label": "New storage / day", "value": human_bytes(storage_per_day)},
        {
            "label": f"Storage over {params.retention_years:g} years",
            "value": human_bytes(storage_total),
        },
        {
            "label": f"With {params.replication_factor:g}x replication",
            "value": human_bytes(storage_replicated),
        },
        {"label": "Ingress", "value": human_bytes(ingress) + "/s"},
        {"label": "Egress", "value": human_bytes(egress) + "/s"},
        {
            "label": f"Cache for hottest {params.cache_hot_fraction:.0%} of daily reads",
            "value": human_bytes(cache_bytes),
        },
        {"label": "App servers at peak", "value": str(int(servers))},
    ]
    return {"input": asdict(params), "numbers": numbers, "summary": summary}
