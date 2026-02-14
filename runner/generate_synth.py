from __future__ import annotations

import argparse
import json
import math
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROUTE_WEIGHTS = [
    ("/v1/chat/completions", 0.70),
    ("/v1/embeddings", 0.20),
    ("/health", 0.10),
]

TENANTS = [f"t_{idx:03d}" for idx in range(1, 41)]
USERS = [f"u_{idx:05d}" for idx in range(1, 4001)]


def _iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _choose_route(rng: random.Random) -> str:
    routes, weights = zip(*ROUTE_WEIGHTS)
    return rng.choices(routes, weights=weights, k=1)[0]


def _method_for_route(route: str) -> str:
    if route == "/health":
        return "GET"
    return "POST"


def _status_for_event(route: str, error_spike: bool, rng: random.Random) -> int:
    if route == "/health":
        return 200 if rng.random() < 0.995 else 503

    if error_spike:
        roll = rng.random()
        if roll < 0.72:
            return 200
        if roll < 0.85:
            return 429
        if roll < 0.95:
            return 500
        return 502

    roll = rng.random()
    if roll < 0.92:
        return 200
    if roll < 0.965:
        return 429
    if roll < 0.99:
        return 400
    return 500


def _latency_ms(route: str, status: int, rng: random.Random) -> float:
    if route == "/health":
        base = rng.lognormvariate(math.log(35), 0.25)
    elif route == "/v1/embeddings":
        base = rng.lognormvariate(math.log(120), 0.35)
    else:
        base = rng.lognormvariate(math.log(260), 0.45)

    if status >= 500:
        base *= 1.8
    elif status == 429:
        base *= 0.75

    return round(base, 2)


def _payload_sizes(route: str, rng: random.Random) -> tuple[int, int]:
    if route == "/health":
        return rng.randint(40, 120), rng.randint(80, 300)
    if route == "/v1/embeddings":
        return rng.randint(500, 1800), rng.randint(1000, 4000)
    return rng.randint(900, 2600), rng.randint(3000, 16000)


def _event_for_timestamp(event_ts: datetime, error_spike: bool, rng: random.Random) -> dict[str, object]:
    route = _choose_route(rng)
    status = _status_for_event(route, error_spike=error_spike, rng=rng)
    request_bytes, response_bytes = _payload_sizes(route, rng)

    return {
        "request_id": f"req_{uuid.uuid4().hex[:20]}",
        "ts": _iso_z(event_ts),
        "tenant_id": rng.choice(TENANTS),
        "user_id": rng.choice(USERS),
        "route": route,
        "method": _method_for_route(route),
        "status": status,
        "latency_ms": _latency_ms(route, status, rng),
        "request_bytes": request_bytes,
        "response_bytes": response_bytes,
        "app": "gateway",
        "env": "prod",
    }


def _hour_partition(out_root: Path, hour_dt: datetime) -> Path:
    return (
        out_root
        / f"year={hour_dt.year:04d}"
        / f"month={hour_dt.month:02d}"
        / f"day={hour_dt.day:02d}"
        / f"hour={hour_dt.hour:02d}"
    )


def generate(out_root: Path, hours: int, events_per_hour: int, seed: int) -> tuple[int, int]:
    rng = random.Random(seed)

    end_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    start_hour = end_hour - timedelta(hours=max(hours - 1, 0))

    file_count = 0
    event_count = 0

    for hour_idx in range(hours):
        hour_dt = start_hour + timedelta(hours=hour_idx)
        hour_dir = _hour_partition(out_root, hour_dt)
        hour_dir.mkdir(parents=True, exist_ok=True)

        target_file = hour_dir / "part-0001.jsonl"
        error_spike = rng.random() < 0.20

        with target_file.open("w", encoding="utf-8") as handle:
            for _ in range(events_per_hour):
                offset_ms = rng.randint(0, 3_599_999)
                event_ts = hour_dt + timedelta(milliseconds=offset_ms)
                payload = _event_for_timestamp(event_ts=event_ts, error_spike=error_spike, rng=rng)
                handle.write(json.dumps(payload, separators=(",", ":")))
                handle.write("\n")
                event_count += 1

        file_count += 1

    return file_count, event_count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthetic partitioned JSONL request logs.")
    parser.add_argument("--out", default="data/requests", help="Output root for hive-partitioned files")
    parser.add_argument("--hours", type=int, default=6, help="Number of hourly partitions to generate")
    parser.add_argument("--events-per-hour", type=int, default=2000, help="Events per hour partition")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible output")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)

    files, events = generate(
        out_root=out_root,
        hours=args.hours,
        events_per_hour=args.events_per_hour,
        seed=args.seed,
    )
    print(f"Generated {events} events across {files} partition files under {out_root}")


if __name__ == "__main__":
    main()
