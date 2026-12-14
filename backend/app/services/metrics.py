import math
import threading
import time


class MetricsService:
    def __init__(self) -> None:
        self._started_at = time.monotonic()
        self._lock = threading.Lock()
        self._counters = {
            "commands_total": 0,
            "commands_approved": 0,
            "commands_rejected": 0,
            "emergency_stops": 0,
            "safety_resets": 0,
            "scenario_runs": 0,
            "simulation_steps": 0,
            "simulation_resets": 0,
            "agent_ticks": 0,
            "transport_errors": 0,
            "websocket_connections": 0,
            "fault_events": 0,
        }
        self._timings: dict[str, dict[str, float | int]] = {}

    def increment(self, name: str, amount: int = 1) -> None:
        if amount < 0:
            raise ValueError("metric counter increments must be nonnegative")
        with self._lock:
            if name not in self._counters:
                raise KeyError(f"unknown metric counter: {name}")
            self._counters[name] += amount

    def observe_ms(self, name: str, duration_ms: float) -> None:
        if not math.isfinite(duration_ms) or duration_ms < 0:
            raise ValueError("metric duration must be finite and nonnegative")
        with self._lock:
            metric = self._timings.setdefault(
                name,
                {
                    "count": 0,
                    "sum_ms": 0.0,
                    "min_ms": duration_ms,
                    "max_ms": duration_ms,
                },
            )
            metric["count"] += 1
            metric["sum_ms"] += duration_ms
            metric["min_ms"] = min(metric["min_ms"], duration_ms)
            metric["max_ms"] = max(metric["max_ms"], duration_ms)

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            timings = {
                name: {
                    **metric,
                    "mean_ms": metric["sum_ms"] / metric["count"],
                }
                for name, metric in self._timings.items()
            }
            return {
                "uptime_seconds": round(time.monotonic() - self._started_at, 3),
                "counters": dict(self._counters),
                "latency_ms": timings,
            }
