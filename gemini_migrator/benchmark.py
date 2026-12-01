"""Latency and throughput benchmarker for Gemini 3.5 Flash-Lite migration verification."""

from dataclasses import dataclass
import json
import math
import os
import time
from typing import Callable, Dict, List, Optional
import urllib.error
import urllib.request


@dataclass(frozen=True)
class BenchmarkResult:
    """Latency percentile and throughput summary for a Gemini model."""

    model: str
    mode: str
    iterations: int
    success_count: int
    error_count: int
    min_ms: float
    p50_ms: float
    p95_ms: float
    max_ms: float
    avg_ms: float
    samples_ms: List[float]

    def to_dict(self) -> Dict[str, object]:
        return {
            "model": self.model,
            "mode": self.mode,
            "iterations": self.iterations,
            "success_count": self.success_count,
            "error_count": self.error_count,
            "min_ms": self.min_ms,
            "p50_ms": self.p50_ms,
            "p95_ms": self.p95_ms,
            "max_ms": self.max_ms,
            "avg_ms": self.avg_ms,
            "samples_ms": self.samples_ms,
        }


def compute_percentile(sorted_values: List[float], percentile: float) -> float:
    """Compute linear-interpolated percentile from a pre-sorted non-empty list."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return round(sorted_values[0], 2)
    rank = (percentile / 100.0) * (len(sorted_values) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return round(sorted_values[low], 2)
    weight = rank - low
    value = sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight
    return round(value, 2)


def _live_gemini_probe(model: str, prompt: str, api_key: str, timeout_s: float = 15.0) -> None:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"Gemini API returned HTTP {resp.status}")
        resp.read()


def _mock_probe(model: str, _prompt: str) -> None:
    # Deterministic lightweight workload simulating faster flash-lite routing.
    base_delay = 0.004 if "flash-lite" in model else 0.008
    time.sleep(base_delay)


def run_benchmark(
    model: str = "gemini-3.5-flash-lite",
    iterations: int = 5,
    prompt: str = "Reply with OK.",
    mode: str = "mock",
    api_key: Optional[str] = None,
    probe_fn: Optional[Callable[[str, str], None]] = None,
) -> BenchmarkResult:
    """Benchmark request latency across N iterations in mock, live, or custom probe mode."""
    if iterations < 1:
        raise ValueError("iterations must be >= 1")

    resolved_key = api_key or os.environ.get("GEMINI_API_KEY", "")
    if probe_fn is not None:
        runner = probe_fn
        active_mode = mode
    elif mode == "live":
        if not resolved_key:
            raise ValueError("GEMINI_API_KEY is required when mode='live'")
        runner = lambda m, p: _live_gemini_probe(m, p, resolved_key)
        active_mode = "live"
    else:
        runner = _mock_probe
        active_mode = "mock"

    samples: List[float] = []
    errors = 0
    for _ in range(iterations):
        start = time.perf_counter()
        try:
            runner(model, prompt)
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            samples.append(elapsed_ms)
        except (urllib.error.URLError, RuntimeError, OSError):
            errors += 1

    sorted_samples = sorted(samples)
    if sorted_samples:
        min_ms = round(sorted_samples[0], 2)
        max_ms = round(sorted_samples[-1], 2)
        avg_ms = round(sum(sorted_samples) / len(sorted_samples), 2)
        p50_ms = compute_percentile(sorted_samples, 50.0)
        p95_ms = compute_percentile(sorted_samples, 95.0)
    else:
        min_ms = max_ms = avg_ms = p50_ms = p95_ms = 0.0

    return BenchmarkResult(
        model=model,
        mode=active_mode,
        iterations=iterations,
        success_count=len(samples),
        error_count=errors,
        min_ms=min_ms,
        p50_ms=p50_ms,
        p95_ms=p95_ms,
        max_ms=max_ms,
        avg_ms=avg_ms,
        samples_ms=samples,
    )
