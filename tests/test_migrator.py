"""Unit tests for Gemini 3.5 Flash-Lite scanner, migrator, benchmarker, and CLI."""

import json
import tempfile
import unittest
from pathlib import Path

from gemini_migrator.benchmark import compute_percentile, run_benchmark
from gemini_migrator.cli import main
from gemini_migrator.scanner import migrate_path, scan_path, scan_text


class TestGeminiMigrator(unittest.TestCase):
    def test_scan_text_preserves_models_prefix_and_ignores_unrelated_models(self) -> None:
        sample = (
            'const a = "gemini-2.5-flash";\n'
            'model = "models/gemini-2.5-flash-preview"\n'
            'keep = "gemini-3.5-flash-lite"\n'
        )
        findings, updated = scan_text(sample)
        self.assertEqual(len(findings), 2)
        self.assertEqual(findings[0].replacement_text, "gemini-3.5-flash-lite")
        self.assertEqual(findings[1].replacement_text, "models/gemini-3.5-flash-lite")
        self.assertIn('const a = "gemini-3.5-flash-lite";', updated)
        self.assertIn('model = "models/gemini-3.5-flash-lite"', updated)

    def test_dry_run_vs_apply_and_skip_ignored_directories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_file = root / "app.py"
            ignored_file = root / "node_modules" / "pkg" / "index.js"
            ignored_file.parent.mkdir(parents=True)

            app_file.write_text('MODEL = "gemini-2.5-flash"\n', encoding="utf-8")
            ignored_file.write_text('const m = "gemini-2.5-flash";\n', encoding="utf-8")

            dry = scan_path(root)
            self.assertEqual(dry.files_scanned, 1)
            self.assertEqual(dry.total_findings, 1)
            self.assertIn("-MODEL = \"gemini-2.5-flash\"", dry.diffs[str(app_file)])
            self.assertIn("gemini-2.5-flash", app_file.read_text(encoding="utf-8"))

            applied = migrate_path(root, apply=True)
            self.assertTrue(applied.applied)
            self.assertEqual(app_file.read_text(encoding="utf-8"), 'MODEL = "gemini-3.5-flash-lite"\n')
            # Ignored file remains untouched.
            self.assertIn("gemini-2.5-flash", ignored_file.read_text(encoding="utf-8"))

    def test_benchmark_percentiles_and_custom_probe(self) -> None:
        self.assertEqual(compute_percentile([10.0, 20.0, 30.0, 40.0], 50.0), 25.0)
        calls = []

        def fake_probe(model: str, prompt: str) -> None:
            calls.append((model, prompt))

        res = run_benchmark(model="gemini-3.5-flash-lite", iterations=4, probe_fn=fake_probe, mode="custom")
        self.assertEqual(res.success_count, 4)
        self.assertEqual(res.error_count, 0)
        self.assertEqual(len(calls), 4)

    def test_cli_scan_fail_on_findings_and_benchmark_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "client.ts"
            target.write_text('export const MODEL = "gemini-2.5-flash";\n', encoding="utf-8")

            rc_fail = main(["scan", str(target), "--fail-on-findings"])
            self.assertEqual(rc_fail, 1)

            rc_apply = main(["migrate", str(target), "--apply"])
            self.assertEqual(rc_apply, 0)

            rc_ok = main(["scan", str(target), "--fail-on-findings"])
            self.assertEqual(rc_ok, 0)

            rc_bench = main(["benchmark", "--iterations", "2", "--mode", "mock", "--json"])
            self.assertEqual(rc_bench, 0)


if __name__ == "__main__":
    unittest.main()
