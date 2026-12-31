import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class GameQACLI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-m", "gameqa", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
        )

    def result(self, proc, code=0):
        self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)

    def log(self, text, encoding="utf-8"):
        p = self.dir / "test.log"
        p.write_text(text, encoding=encoding)
        return p

    def frames(self, values, name="frames.csv"):
        p = self.dir / name
        with p.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["index", "frame_ms"])
            for i, v in enumerate(values):
                w.writerow([i, v])
        return p

    def test_log_severity_and_no_zero_summary_false_positive(self):
        p = self.log("0 errors, 0 warnings\nINFO: Loading\nWARNING: shader fallback\nERROR: failed to load scene\n")
        r = self.result(self.cli("logs", p, "--json"))
        self.assertEqual(r["counts"], {"error": 1, "warning": 1})
        self.assertEqual(r["assessment"], "unknown")
        self.assertEqual(r["findings"][0]["line"], 3)
        self.assertEqual(r["findings"][1]["severity"], "error")

    def test_utf16_and_line_limit(self):
        p = self.log("WARNING: slow\nERROR: fail\nERROR: another failure\n", "utf-16")
        r = self.result(self.cli("logs", p, "--max-findings", 1, "--json"))
        self.assertEqual(r["counts"]["error"], 2)
        self.assertEqual(len(r["findings"]), 1)
        self.assertEqual(r["omitted_findings"], 2)

    def test_exit_status_and_gate_are_distinct(self):
        p = self.log("WARNING: fallback\n")
        r = self.result(self.cli("logs", p, "--exit-code", 0, "--fail-on", "warning", "--json"), 1)
        self.assertEqual(r["process_exit_code"], 0)
        self.assertTrue(r["gate_failed"])
        self.assertEqual(r["assessment"], "failed")

    def test_nonzero_process_exit_fails_even_without_diagnostics(self):
        r = self.result(self.cli("logs", self.log("stopped\n"), "--exit-code", 7, "--json"), 1)
        self.assertEqual(r["process_exit_code"], 7)
        self.assertEqual(r["assessment"], "failed")

    def test_redact_likely_credentials_and_terminal_controls(self):
        p = self.log("\x1b[31mERROR: Authorization: Bearer abcsecret \nWARNING: api_key=foo123 password=hidden\n")
        r = self.result(self.cli("logs", p, "--json"))
        s = json.dumps(r)
        self.assertNotIn("abcsecret", s)
        self.assertNotIn("foo123", s)
        self.assertNotIn("hidden", s)
        self.assertNotIn("\\u001b", s)

    def test_frame_metrics_and_hitches(self):
        r = self.result(self.cli("frames", self.frames([10, 10, 20, 40]), "--hitch-ms", 30, "--json"))
        self.assertEqual(r["sample_count"], 4)
        self.assertAlmostEqual(r["mean_ms"], 20.0)
        self.assertAlmostEqual(r["fps"], 50.0)
        self.assertEqual(r["p95_ms"], 40.0)
        self.assertEqual(r["hitches"], 1)

    def test_frame_baseline_gate(self):
        new = self.frames([16, 20, 20, 20])
        base = self.frames([15, 15, 15, 15], "baseline.csv")
        r = self.result(self.cli("frames", new, "--baseline", base, "--max-regression-pct", 10, "--json"), 1)
        self.assertAlmostEqual(r["comparison"]["p95_change_pct"], 100/3)
        self.assertTrue(r["gate_failed"])

    def test_frame_gate_passes_and_hitch_boundary_is_inclusive(self):
        r = self.result(self.cli("frames", self.frames([14, 16, 16]), "--max-p95-ms", 16, "--hitch-ms", 16, "--json"))
        self.assertFalse(r["gate_failed"])
        self.assertEqual(r["hitches"], 2)

    def test_invalid_frame_values_rejected(self):
        for val in ("nan", "inf", "0", "-1", "abc", ""):
            with self.subTest(value=val):
                p = self.frames([10, val])
                proc = self.cli("frames", p, "--json")
                self.assertEqual(proc.returncode, 2)
                self.assertIn("row 3", proc.stderr)

    def test_header_only_and_missing_column_rejected(self):
        self.assertEqual(self.cli("frames", self.frames([])).returncode, 2)
        p = self.dir / "wrong.csv"
        p.write_text("fps\n60\n", encoding="utf-8")
        self.assertEqual(self.cli("frames", p).returncode, 2)

    def test_regression_gate_requires_baseline(self):
        proc = self.cli("frames", self.frames([16]), "--max-regression-pct", 5)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("baseline", proc.stderr)

    def test_run_preserves_process_exit_and_log(self):
        log = self.dir / "run.log"
        r = self.result(self.cli("run", "--log", log, "--json", "--", sys.executable, "-c", "print('ERROR: synthetic'); raise SystemExit(7)"), 1)
        self.assertEqual(r["process_exit_code"], 7)
        self.assertEqual(r["assessment"], "failed")
        self.assertIn("ERROR: synthetic", log.read_text(encoding="utf-8"))
        self.assertEqual(r["counts"]["error"], 1)

    def test_run_success_and_refuse_overwrite(self):
        log = self.dir / "run.log"
        r = self.result(self.cli("run", "--log", log, "--json", "--", sys.executable, "-c", "print('QA passed')"))
        self.assertEqual(r["process_exit_code"], 0)
        self.assertEqual(r["assessment"], "passed")
        existing = log.read_bytes()
        proc = self.cli("run", "--log", log, "--json", "--", sys.executable, "-c", "print('oops')")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(log.read_bytes(), existing)

    def test_run_times_out_and_keeps_log(self):
        log = self.dir / "timeout.log"
        r = self.result(self.cli("run", "--log", log, "--timeout", "0.15", "--json", "--", sys.executable, "-c", "import time; time.sleep(20)"), 1)
        self.assertTrue(r["timed_out"])
        self.assertEqual(r["assessment"], "failed")
        self.assertTrue(log.is_file())

    def test_run_requires_explicit_separator_and_command(self):
        self.assertEqual(self.cli("run", "--log", self.dir / "x.log").returncode, 2)
        self.assertEqual(self.cli("run", "--log", self.dir / "x.log", sys.executable).returncode, 2)

    def test_missing_input_error(self):
        self.assertEqual(self.cli("logs", self.dir/"missing.log").returncode, 2)

    def test_redact_basic_authorization_and_quoted_values(self):
        p = self.log('ERROR: Authorization: Basic dXNlcjpwYXNz\nWARNING: {"password": "two words", "token": "alpha beta"}\n')
        s = self.result(self.cli("logs", p, "--json"))
        serialized = json.dumps(s)
        self.assertNotIn("dXNlcjpwYXNz", serialized)
        self.assertNotIn("two words", serialized)
        self.assertNotIn("alpha beta", serialized)

    def test_csv_unterminated_quotes_rejected(self):
        p = self.dir / "bad.csv"
        p.write_text('frame_ms\n"12\n', encoding="utf-8")
        self.assertEqual(self.cli("frames", p).returncode, 2)

    def test_extreme_frame_metrics_are_rejected_cleanly(self):
        for v in ("1e308", "5e-324"):
            with self.subTest(value=v):
                proc = self.cli("frames", self.frames([v, v]), "--json")
                self.assertEqual(proc.returncode, 2)
                self.assertNotIn("Traceback", proc.stderr)

    def test_custom_column_and_utf16_frames(self):
        p = self.dir / "utf16.csv"
        p.write_text("elapsed_ms\n10\n20\n", encoding="utf-16")
        r = self.result(self.cli("frames", p, "--column", "elapsed_ms", "--json"))
        self.assertEqual(r["mean_ms"], 15)

    def test_batch_file_launch_requires_explicit_interpreter_on_windows(self):
        if sys.platform != "win32":
            self.skipTest("Windows batch handling")
        script = self.dir / "child.cmd"
        script.write_text("@echo hello\n", encoding="ascii")
        proc = self.cli("run", "--log", self.dir / "should-not-exist.log", "--", script)
        self.assertEqual(proc.returncode, 2)
        self.assertFalse((self.dir / "should-not-exist.log").exists())


    def test_build_zipapp_is_runnable_and_does_not_overwrite(self):
        target = self.dir / "gameqa.pyz"
        cmd = [sys.executable, "-B", str(ROOT / "tools" / "build_zipapp.py"), str(target)]
        first = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertTrue(target.is_file())
        saved = target.read_bytes()
        version = subprocess.run([sys.executable,"-B",str(target),"--version"], capture_output=True,text=True,encoding="utf-8")
        self.assertEqual(version.returncode, 0)
        self.assertEqual(version.stdout.strip(),"0.1.0")
        report = subprocess.run([sys.executable,"-B",str(target),"frames",str(self.frames([10,20])),"--json"], capture_output=True,text=True,encoding="utf-8")
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(json.loads(report.stdout)["mean_ms"],15.0)
        repeat = subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding="utf-8")
        self.assertNotEqual(repeat.returncode,0)
        self.assertEqual(target.read_bytes(),saved)


if __name__ == "__main__":
    unittest.main()
