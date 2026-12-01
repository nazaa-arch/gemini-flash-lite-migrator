"""CLI for scanning, migrating deprecated Gemini models, and benchmarking flash-lite latency."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from typing import List, Optional

from .benchmark import run_benchmark
from .scanner import TARGET_MODEL, migrate_path


def _cmd_scan(args: argparse.Namespace) -> int:
    outcome = migrate_path(Path(args.path), apply=False)
    payload = {
        "files_scanned": outcome.files_scanned,
        "files_with_findings": outcome.files_with_findings,
        "total_findings": outcome.total_findings,
        "target_model": TARGET_MODEL,
        "findings": [asdict(f) for f in outcome.findings],
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"Scanned {outcome.files_scanned} file(s): found {outcome.total_findings} "
            f"deprecated reference(s) across {outcome.files_with_findings} file(s)."
        )
        for item in outcome.findings:
            print(
                f"  - {item.file_path}:{item.line}:{item.column} "
                f"{item.matched_text} -> {item.replacement_text}"
            )
    return 1 if (args.fail_on_findings and outcome.total_findings > 0) else 0


def _cmd_migrate(args: argparse.Namespace) -> int:
    outcome = migrate_path(Path(args.path), apply=args.apply)
    mode_label = "APPLIED" if args.apply else "DRY-RUN"
    print(
        f"[{mode_label}] Scanned {outcome.files_scanned} file(s), "
        f"{outcome.total_findings} replacement(s) in {outcome.files_with_findings} file(s)."
    )
    if args.show_diff or not args.apply:
        for diff_text in outcome.diffs.values():
            if diff_text:
                print(diff_text)
    return 0


def _cmd_benchmark(args: argparse.Namespace) -> int:
    result = run_benchmark(
        model=args.model,
        iterations=args.iterations,
        prompt=args.prompt,
        mode=args.mode,
    )
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(
            f"Benchmark [{result.mode}] model={result.model} "
            f"ok={result.success_count}/{result.iterations} "
            f"min={result.min_ms}ms p50={result.p50_ms}ms "
            f"p95={result.p95_ms}ms max={result.max_ms}ms avg={result.avg_ms}ms"
        )
    return 0 if result.error_count == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gemini-migrator",
        description="Scan, migrate gemini-2.5-flash -> gemini-3.5-flash-lite, and benchmark latency.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Scan path for deprecated Gemini model strings.")
    p_scan.add_argument("path", help="File or directory to scan.")
    p_scan.add_argument("--json", action="store_true", help="Output findings as JSON.")
    p_scan.add_argument("--fail-on-findings", action="store_true", help="Exit 1 if deprecated models exist.")
    p_scan.set_defaults(func=_cmd_scan)

    p_mig = sub.add_parser("migrate", help="Preview or apply migration to gemini-3.5-flash-lite.")
    p_mig.add_argument("path", help="File or directory to migrate.")
    p_mig.add_argument("--apply", action="store_true", help="Write changes to disk (default is dry-run).")
    p_mig.add_argument("--show-diff", action="store_true", help="Print unified diffs.")
    p_mig.set_defaults(func=_cmd_migrate)

    p_bench = sub.add_parser("benchmark", help="Run latency benchmark (mock or live with GEMINI_API_KEY).")
    p_bench.add_argument("--model", default=TARGET_MODEL, help="Target Gemini model ID.")
    p_bench.add_argument("--iterations", type=int, default=5, help="Number of probe iterations.")
    p_bench.add_argument("--prompt", default="Reply with OK.", help="Prompt sent to probe.")
    p_bench.add_argument("--mode", choices=["mock", "live"], default="mock", help="Benchmark mode.")
    p_bench.add_argument("--json", action="store_true", help="Output JSON metrics.")
    p_bench.set_defaults(func=_cmd_benchmark)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
