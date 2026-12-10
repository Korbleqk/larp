"""Tests for tools/measure/compare.py: synthetic reports only.

No GPU, no PresentMon binary, no game: the reports are made here and written
to temp dirs, and the hostname used for redaction is patched.
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Also importable as tools.measure.tests.test_compare, where this folder is not on the path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402
from support import analyze  # noqa: E402

import compare  # noqa: E402

SHA = {name: digit * 64 for name, digit in zip(
    ("larp_a", "larp_b", "game", "save", "settings", "options", "csv_a", "csv_b", "other"), "123456789")}


def make_report(**overrides) -> dict:
    """A valid report; a dotted override ("host.gpu") reaches into an object."""
    report = {
        "schema": "larp-measure-report@1",
        "tag": "base-1",
        "utc": "2026-12-06T12:10:00Z",
        "scene_id": "town",
        "console": "series-s",
        "status": "pass",
        "exit_code": 0,
        "identity": {
            "larp_sha256": SHA["larp_a"],
            "larp_name": "larp.exe",
            "game_sha256": SHA["game"],
            "save_sha256": SHA["save"],
            "settings_sha256": SHA["settings"],
            "options_sha256": SHA["options"],
            "presentmon_sha256": None,
            "presentmon_version": "2.6.1",
        },
        "host": dict(support.FAKE_HOST),
        "capture": {
            "valid": True,
            "reason": "",
            "load_s": 42.0,
            "seconds": 300.0,
            "presents": 15000,
            "samples": 20,
            "samples_with_picture": 20,
            "integrity": None,
            "presentmon_exit": 0,
            "title_exit_code": 0,
        },
        "metrics": {
            "fps": 50.0,
            "median_ms": 20.0,
            "p95_ms": 25.0,
            "p99_ms": 40.0,
            "max_ms": 80.0,
            "frames_over_250ms": 0,
            "frames_over_500ms": 0,
            "frames_over_1000ms": 0,
            "card_vram_mb": {"min": 4000.0, "median": 4200.0, "max": 4500.0},
            "process_vram_mb": 3100.0,
            "working_set_mb": {"min": 2000.0, "median": 2100.0, "max": 2200.0},
            "busy_threads": {"min": 1.5, "median": 2.0, "max": 2.5},
        },
        "measure_sec": 300,
        "env": {"LARP_UPSCALER": "dlss", "LARP_FRAME_GENERATION": "off"},
        "extra_args": "",
        "flags": [],
        "evidence": [],
        "source": {"summary_sha256": None, "csv_sha256": SHA["csv_a"], "log_sha256": None},
    }
    for field, value in overrides.items():
        target = report
        *parents, last = field.split(".")
        for part in parents:
            target = target[part]
        target[last] = value
    return report


def make_candidate(**overrides) -> dict:
    return make_report(**{
        "tag": "cand-1", "identity.larp_sha256": SHA["larp_b"], "source.csv_sha256": SHA["csv_b"], **overrides,
    })


class CompareTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="larp-compare-test-")
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        patcher = mock.patch.object(analyze, "_hostname", lambda: support.FAKE_HOSTNAME)
        patcher.start()
        self.addCleanup(patcher.stop)

    def main(self, *argv) -> tuple[int, str]:
        """Run the tool; return (exit code, everything it printed)."""
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            try:
                code = compare.main([str(arg) for arg in argv])
            except SystemExit as exc:
                code = exc.code
        return code, printed.getvalue()

    def run_case(self, baseline, candidate, *, schema_ok: bool = True, vary=()):
        """Compare two reports (dicts, or raw file text); return (exit code, result, Markdown)."""
        paths = []
        for role, data in (("baseline", baseline), ("candidate", candidate)):
            path = self.dir / f"{role}.report.json"
            if isinstance(data, dict):
                if schema_ok:
                    support.validate(data, support.load_schema())
                data = json.dumps(data)
            path.write_text(data, encoding="utf-8", newline="\n")
            paths.append(path)
        options = [arg for name in vary for arg in ("--vary-env", name)]
        code, self.printed = self.main(*paths, self.dir / "out" / "ab", *options)
        self.json_text = (self.dir / "out" / "ab.comparison.json").read_text(encoding="utf-8")
        markdown = (self.dir / "out" / "ab.comparison.md").read_text(encoding="utf-8")
        result = json.loads(self.json_text)
        self.assertEqual(result["schema"], "larp-measure-comparison@1")
        self.assertEqual(result["exit_code"], code)
        self.assertEqual(compare.EXIT_FOR_STATUS[result["status"]], code)
        self.assertIn(f"**{result['status']}**", markdown)
        return code, result, markdown

    def assert_no_verdict(self, result, markdown):
        self.assertNotEqual(result["status"], "comparable")
        self.assertEqual(result["metrics"], {})
        self.assertTrue(result["problems"])
        self.assertIn("No performance conclusion", markdown)
        self.assertNotIn("## Metrics", markdown)
        for word in ("improved", "regressed", "absolute_delta"):
            self.assertNotIn(word, self.json_text)

    def assert_invalid(self, baseline, candidate, problem, **kwargs):
        code, result, markdown = self.run_case(baseline, candidate, **kwargs)
        self.assertEqual(code, 1)
        self.assert_no_verdict(result, markdown)
        self.assertIn(problem, " ".join(result["problems"]))
        return result

    def assert_inconclusive(self, baseline, candidate, *, missing=(), conflicting=(), vary=()):
        code, result, markdown = self.run_case(baseline, candidate, vary=vary)
        self.assertEqual(code, 2)
        self.assert_no_verdict(result, markdown)
        self.assertEqual([item["field"] for item in result["comparability"]["missing"]], list(missing))
        self.assertEqual([item["field"] for item in result["comparability"]["conflicting"]], list(conflicting))
        for field in (*missing, *conflicting):
            self.assertIn(field, markdown)
        return result

    # -- comparable ---------------------------------------------------------

    def test_identical_reports(self):
        code, result, markdown = self.run_case(make_report(), make_report())
        self.assertEqual(code, 0)
        self.assertEqual(result["problems"], [])
        for name, item in result["metrics"].items():
            self.assertEqual(item["absolute_delta"], 0, name)
            self.assertEqual(item["change"], "unchanged", name)
        self.assertEqual(result["metrics_not_compared"], [])
        self.assertIn("same larp build", markdown)
        self.assertIn("same capture file", markdown)

    def test_improvement(self):
        candidate = make_candidate(**{
            "metrics.fps": 62.5, "metrics.median_ms": 16.0, "metrics.p95_ms": 20.0, "metrics.p99_ms": 30.0,
        })
        code, result, markdown = self.run_case(make_report(), candidate)
        self.assertEqual(code, 0)
        self.assertEqual(result["metrics"]["fps"], {
            "unit": "fps", "baseline": 50.0, "candidate": 62.5,
            "absolute_delta": 12.5, "percent_change": 25.0, "change": "improved",
        })
        self.assertEqual(result["metrics"]["median_ms"], {
            "unit": "ms", "baseline": 20.0, "candidate": 16.0,
            "absolute_delta": -4.0, "percent_change": -20.0, "change": "improved",
        })
        self.assertEqual(result["metrics"]["p95_ms"]["absolute_delta"], -5.0)
        self.assertEqual(result["metrics"]["p99_ms"]["percent_change"], -25.0)
        self.assertIn("| p99_ms | ms | 40.0 | 30.0 | -10 | -25% | improved |", markdown)
        self.assertNotIn("same larp build", markdown)
        self.assertEqual(result["scene_id"], "town")

    def test_regression(self):
        candidate = make_candidate(**{"metrics.fps": 40.0, "metrics.median_ms": 25.0, "metrics.frames_over_250ms": 3})
        code, result, _ = self.run_case(make_report(), candidate)
        self.assertEqual(code, 0)
        fps, median, hitches = (result["metrics"][key] for key in ("fps", "median_ms", "frames_over_250ms"))
        self.assertEqual((fps["absolute_delta"], fps["percent_change"], fps["change"]), (-10.0, -20.0, "regressed"))
        self.assertEqual((median["absolute_delta"], median["percent_change"], median["change"]), (5.0, 25.0, "regressed"))
        # No percentage of a zero baseline.
        self.assertEqual((hitches["absolute_delta"], hitches["percent_change"], hitches["change"]), (3, None, "regressed"))

    def test_memory_is_neither_better_nor_worse(self):
        candidate = make_candidate(**{
            "metrics.process_vram_mb": 3200.0, "metrics.card_vram_mb": {"min": 4000.0, "median": 4100.0, "max": 4500.0},
        })
        _, result, _ = self.run_case(make_report(), candidate)
        self.assertEqual(result["metrics"]["process_vram_mb"]["change"], "higher")
        self.assertEqual(result["metrics"]["card_vram_mb.median"]["change"], "lower")
        self.assertEqual(result["metrics"]["card_vram_mb.median"]["unit"], "MB")

    def test_result_is_reproducible(self):
        self.run_case(make_report(), make_candidate())
        first = self.json_text
        self.run_case(make_report(), make_candidate())
        self.assertEqual(self.json_text, first)

    def test_a_report_made_by_analyze_is_accepted(self):
        # A real analyze.py report, whose identity files do not exist here: valid, but not comparable.
        paths = support.write_run(self.dir)
        _, report, _ = support.run_analyze(paths, ["--scene-id", "town"])
        result = self.assert_inconclusive(
            report, report,
            missing=("identity.game_sha256", "identity.save_sha256", "identity.settings_sha256",
                     "identity.options_sha256", "identity.larp_sha256", "env.LARP_FRAME_GENERATION"),
        )
        self.assertEqual(result["inputs"]["baseline"]["status"], "pass")

    # -- metrics --------------------------------------------------------------

    def test_missing_metrics_are_listed_not_derived(self):
        candidate = make_candidate(**{"metrics.p95_ms": None, "metrics.p99_ms": None, "metrics.card_vram_mb": None})
        code, result, markdown = self.run_case(make_report(**{"metrics.p99_ms": None}), candidate)
        self.assertEqual(code, 0)
        self.assertEqual(result["metrics_not_compared"], [
            {"metric": "p95_ms", "reason": "missing in candidate"},
            {"metric": "p99_ms", "reason": "missing in baseline and candidate"},
            {"metric": "card_vram_mb", "reason": "missing in candidate"},
        ])
        self.assertNotIn("p95_ms", result["metrics"])
        self.assertIn("p95_ms: missing in candidate", markdown)

    def test_metrics_of_different_shapes_are_not_compared(self):
        candidate = make_candidate(**{"metrics.card_vram_mb": 4200.0, "metrics.busy_threads": {"median": 2.0}})
        _, result, _ = self.run_case(make_report(), candidate)
        reasons = {item["metric"]: item["reason"] for item in result["metrics_not_compared"]}
        self.assertEqual(set(reasons), {"card_vram_mb", "busy_threads.min", "busy_threads.max"})
        self.assertIn("busy_threads.median", result["metrics"])

    def test_impossible_metrics_are_not_compared(self):
        _, result, _ = self.run_case(make_report(**{"metrics.fps": 0.0, "metrics.max_ms": -1.0}), make_candidate())
        self.assertEqual([item["metric"] for item in result["metrics_not_compared"]], ["fps", "max_ms"])

    def test_no_common_metric_is_inconclusive(self):
        empty = {key: None for key in make_report()["metrics"]}
        code, result, markdown = self.run_case(make_report(metrics=empty), make_candidate())
        self.assertEqual(code, 2)
        self.assert_no_verdict(result, markdown)

    # -- invalid evidence -------------------------------------------------------

    def test_schema_mismatch(self):
        for name, report in (
            ("version", make_report(schema="larp-measure-report@2")),
            ("missing property", {key: value for key, value in make_report().items() if key != "host"}),
            ("extra property", make_report(surprise=1)),
            ("wrong type", make_report(**{"metrics.fps": "50"})),
            ("boolean number", make_report(**{"metrics.fps": True})),
            ("bad hash", make_report(**{"identity.game_sha256": "abc"})),
            ("negative count", make_report(**{"metrics.frames_over_250ms": -1})),
            ("bad stat", make_report(**{"metrics.busy_threads": {"mean": 2.0}})),
            ("bad status", make_report(status="great")),
            ("bad flag", make_report(flags=[1])),
        ):
            for pair in ((report, make_candidate()), (make_candidate(), report)):
                with self.subTest(case=name):
                    self.assert_invalid(*pair, "report_schema_mismatch", schema_ok=False)

    def test_empty_or_malformed_json(self):
        for text, problem in (
            ("", "report_empty"),
            (" \n", "report_empty"),
            ("{this is not json", "report_malformed_json"),
            (json.dumps(make_report())[:-20], "report_malformed_json"),
            (json.dumps(make_report()).replace("50.0", "NaN"), "report_malformed_json"),
            ("[" * 100000, "report_malformed_json"),
            (json.dumps(make_report()).replace("50.0", "1e999"), "report_schema_mismatch"),
            ("[]", "report_schema_mismatch"),
            ("null", "report_schema_mismatch"),
        ):
            with self.subTest(text=text[:20]):
                self.assert_invalid(text, make_candidate(), problem)
                self.assert_invalid(make_report(), text, problem)

    def test_missing_input_file(self):
        path = self.dir / "candidate.report.json"
        path.write_text(json.dumps(make_candidate()), encoding="utf-8")
        code, _ = self.main(self.dir / "absent.report.json", path, self.dir / "ab")
        self.assertEqual(code, 1)
        result = json.loads((self.dir / "ab.comparison.json").read_text(encoding="utf-8"))
        self.assertEqual(result["problems"], ["baseline: report_unreadable"])

    def test_failed_run(self):
        failed = make_candidate(status="fail", exit_code=1, flags=["crash"])
        result = self.assert_invalid(make_report(), failed, "candidate: the run's status is fail")
        self.assertEqual(result["inputs"]["candidate"]["flags"], ["crash"])
        self.assert_invalid(failed, make_report(), "baseline: the run's status is fail")

    def test_inconclusive_run(self):
        unsure = make_candidate(status="inconclusive", exit_code=2, flags=["stale_log"])
        for pair in ((make_report(), unsure), (unsure, make_report())):
            result = self.assert_inconclusive(*pair)
            self.assertIn("the run's status is inconclusive", " ".join(result["problems"]))

    def test_a_failed_run_outweighs_an_inconclusive_one(self):
        self.assert_invalid(
            make_report(status="inconclusive", exit_code=2), make_candidate(status="fail", exit_code=1), "fail")

    def test_a_report_that_contradicts_itself(self):
        self.assert_invalid(make_report(), make_candidate(exit_code=1), "report_inconsistent")
        self.assert_invalid(make_report(**{"capture.valid": False}), make_candidate(), "report_inconsistent")

    # -- comparability ------------------------------------------------------------

    def test_conflicting_fields(self):
        for field, value in (
            ("scene_id", "desert"),
            ("console", "series-x"),
            ("measure_sec", 301),
            ("extra_args", "--other"),
            ("identity.game_sha256", SHA["other"]),
            ("identity.save_sha256", SHA["other"]),
            ("identity.settings_sha256", SHA["other"]),
            ("identity.options_sha256", SHA["other"]),
            ("identity.presentmon_version", "1.10.0"),
            ("host.gpu", "Other GPU"),
            ("host.driver", "560.1"),
            ("host.cpu", "Other CPU"),
            ("host.ram_bytes", 17179869184),
            ("host.os", "Windows-11-10.0.26100-SP0"),
            ("host.windows_build", "10.0.26100"),
            ("capture.seconds", 303.0),
        ):
            with self.subTest(field=field):
                # Even a large gain is no verdict.
                self.assert_inconclusive(
                    make_report(), make_candidate(**{field: value, "metrics.fps": 500.0}), conflicting=(field,))

    def test_missing_fields(self):
        for field in (*compare.MATCHED_FIELDS, compare.BUILD_FIELD, "capture.seconds"):
            with self.subTest(field=field):
                self.assert_inconclusive(make_report(**{field: None}), make_candidate(), missing=(field,))
                result = self.assert_inconclusive(
                    make_report(**{field: None}), make_candidate(**{field: None}), missing=(field,))
                self.assertEqual(result["comparability"]["missing"][0]["in"], ["baseline", "candidate"])

    def test_blank_scene_or_zero_window_is_missing(self):
        self.assert_inconclusive(make_report(scene_id=" "), make_candidate(scene_id=" "), missing=("scene_id",))
        self.assert_inconclusive(make_report(measure_sec=0), make_candidate(measure_sec=0), missing=("measure_sec",))

    def test_capture_durations_within_tolerance(self):
        code, _, _ = self.run_case(make_report(), make_candidate(**{"capture.seconds": 298.5}))
        self.assertEqual(code, 0)

    def test_presentmon_absence_is_a_note(self):
        code, _, markdown = self.run_case(make_report(**{"identity.presentmon_version": None}), make_candidate())
        self.assertEqual(code, 0)
        self.assertIn("identity.presentmon_version is not recorded in baseline", markdown)

    def test_every_mismatch_is_listed(self):
        self.assert_inconclusive(
            make_report(scene_id=None),
            make_candidate(**{"host.gpu": "Other GPU", "identity.game_sha256": SHA["other"]}),
            missing=("scene_id",), conflicting=("identity.game_sha256", "host.gpu"),
        )

    # -- upscaler, frame generation, other settings -----------------------------------

    def env(self, **changes) -> dict:
        env = {**make_report()["env"], **changes}
        return {key: value for key, value in env.items() if value != "unset"}

    def test_upscaler_mismatch(self):
        for value in ("fsr", "off"):
            self.assert_inconclusive(
                make_report(), make_candidate(env=self.env(LARP_UPSCALER=value)), conflicting=("env.LARP_UPSCALER",))

    def test_upscaler_not_recorded(self):
        # Unset, larp takes whichever upscaler is ready: two such runs need not have had the same one.
        for value in ("unset", "", " ", None):
            env = self.env(LARP_UPSCALER=value)
            self.assert_inconclusive(make_report(env=env), make_candidate(env=env), missing=("env.LARP_UPSCALER",))

    def test_frame_generation_on_one_side(self):
        self.assert_inconclusive(
            make_report(), make_candidate(env=self.env(LARP_FRAME_GENERATION="2x")),
            conflicting=("env.LARP_FRAME_GENERATION",))

    def test_frame_generation_on_both_sides(self):
        # The same mode twice is still not a native-rendering comparison.
        for value in ("2x", "6", 1, True):
            env = self.env(LARP_FRAME_GENERATION=value)
            result = self.assert_inconclusive(
                make_report(env=env), make_candidate(env=env), conflicting=("env.LARP_FRAME_GENERATION",))
            self.assertIn("baseline and candidate", result["comparability"]["conflicting"][0]["reason"])

    def test_frame_generation_not_recorded(self):
        env = self.env(LARP_FRAME_GENERATION="unset")
        self.assert_inconclusive(make_report(env=env), make_candidate(env=env), missing=("env.LARP_FRAME_GENERATION",))

    def test_frame_generation_off_spellings(self):
        for value in ("OFF", "0", 0):
            code, _, _ = self.run_case(make_report(), make_candidate(env=self.env(LARP_FRAME_GENERATION=value)))
            self.assertEqual(code, 0)

    def test_other_environment_settings(self):
        self.assert_inconclusive(
            make_report(env=self.env(LARP_REFLEX="on")), make_candidate(env=self.env(LARP_REFLEX="off")),
            conflicting=("env.LARP_REFLEX",))
        self.assert_inconclusive(
            make_report(), make_candidate(env=self.env(LARP_UPSCALER_SCALE="native")),
            missing=("env.LARP_UPSCALER_SCALE",))

    def test_redacted_settings_are_reported_as_unverified(self):
        env = self.env(LARP_DLSS_PATH="<PATH>")
        code, result, markdown = self.run_case(make_report(env=env), make_candidate(env=env))
        self.assertEqual(code, 0)
        self.assertEqual(result["comparability"]["unverified"], ["env.LARP_DLSS_PATH"])
        self.assertIn("env.LARP_DLSS_PATH is redacted in both reports", markdown)

    # -- declared experiment variables (--vary-env) -------------------------------------

    def recomp_pair(self, left="0", right="1", **changes):
        """The same larp build, with LARP_RECOMP off and then on."""
        return (
            make_report(env=self.env(LARP_RECOMP=left)),
            make_candidate(**{
                "identity.larp_sha256": SHA["larp_a"], "env": self.env(LARP_RECOMP=right), **changes,
            }),
        )

    def test_declared_difference_is_comparable(self):
        baseline, candidate = self.recomp_pair(**{"metrics.fps": 60.0})
        code, result, markdown = self.run_case(baseline, candidate, vary=("LARP_RECOMP",))
        self.assertEqual(code, 0)
        self.assertEqual(result["varied_env"], [{"name": "LARP_RECOMP", "baseline": "0", "candidate": "1"}])
        self.assertEqual(result["comparability"]["conflicting"], [])
        self.assertNotIn("env.LARP_RECOMP", result["comparability"]["matched"])
        self.assertEqual(result["metrics"]["fps"]["change"], "improved")
        self.assertIn("## Declared experiment variables\n\n- LARP_RECOMP: 0 -> 1\n", markdown)
        self.assertNotIn("run-to-run variation", markdown)

    def test_undeclared_difference_is_inconclusive(self):
        _, result, markdown = self.run_case(*self.recomp_pair())
        self.assertEqual(result["varied_env"], [])
        self.assertNotIn("Declared experiment variables", markdown)
        self.assertNotIn("run-to-run variation", markdown)
        self.assert_inconclusive(*self.recomp_pair(), conflicting=("env.LARP_RECOMP",))
        # Declaring one variable excuses no other.
        baseline, candidate = self.recomp_pair()
        baseline["env"]["LARP_REFLEX"], candidate["env"]["LARP_REFLEX"] = "on", "off"
        candidate["env"]["LARP_HDR"] = "1"
        self.assert_inconclusive(
            baseline, candidate, vary=("LARP_RECOMP",), missing=("env.LARP_HDR",), conflicting=("env.LARP_REFLEX",))

    def allow(self, *names):
        """Let --vary-env take more names than the reviewed ones, to test the rules about several."""
        return mock.patch.object(compare, "VARY_ENV_ALLOWED", names)

    def test_only_recomp_is_reviewed(self):
        self.assertEqual(compare.VARY_ENV_ALLOWED, ("LARP_RECOMP",))

    def test_repeating_a_declared_variable_changes_nothing(self):
        outputs = set()
        for vary in (("LARP_RECOMP",), ("LARP_RECOMP", "LARP_RECOMP")):
            code, _, markdown = self.run_case(*self.recomp_pair(), vary=vary)
            self.assertEqual(code, 0)
            outputs.add((self.json_text, markdown))
        self.assertEqual(len(outputs), 1)

    def test_several_changed_variables_are_confounded(self):
        baseline, candidate = self.recomp_pair(**{"metrics.fps": 500.0})
        baseline["env"]["LARP_B"], candidate["env"]["LARP_B"] = 1, 2
        with self.allow("LARP_RECOMP", "LARP_B"):
            for vary in (("LARP_RECOMP", "LARP_B"), ("LARP_B", "LARP_RECOMP", "LARP_B")):
                result = self.assert_inconclusive(
                    baseline, candidate, vary=vary, conflicting=("env.LARP_B", "env.LARP_RECOMP"))
                self.assertEqual(
                    result["comparability"]["conflicting"][0]["reason"], "changes together with env.LARP_RECOMP")
                # What was declared is still on record.
                self.assertEqual(result["varied_env"], [
                    {"name": "LARP_B", "baseline": 1, "candidate": 2},
                    {"name": "LARP_RECOMP", "baseline": "0", "candidate": "1"},
                ])

    def test_several_declared_variables_of_which_one_changed(self):
        baseline, candidate = self.recomp_pair()
        baseline["env"]["LARP_B"] = candidate["env"]["LARP_B"] = "x"
        with self.allow("LARP_RECOMP", "LARP_B"):
            code, result, markdown = self.run_case(baseline, candidate, vary=("LARP_RECOMP", "LARP_B"))
        self.assertEqual(code, 0)
        self.assertEqual(len(result["varied_env"]), 2)
        self.assertIn("env.LARP_B is declared as varied, but is the same in both reports", markdown)

    def test_changed_variable_and_build_are_confounded(self):
        pair = self.recomp_pair(**{"identity.larp_sha256": SHA["larp_b"], "metrics.fps": 500.0})
        result = self.assert_inconclusive(
            *pair, vary=("LARP_RECOMP",), conflicting=("identity.larp_sha256", "env.LARP_RECOMP"))
        self.assertEqual(
            [item["reason"] for item in result["comparability"]["conflicting"]],
            ["changes together with env.LARP_RECOMP", "changes together with identity.larp_sha256"])
        pair[0]["env"]["LARP_B"], pair[1]["env"]["LARP_B"] = "x", "y"
        with self.allow("LARP_RECOMP", "LARP_B"):
            self.assert_inconclusive(
                *pair, vary=("LARP_RECOMP", "LARP_B"),
                conflicting=("identity.larp_sha256", "env.LARP_B", "env.LARP_RECOMP"))

    def test_two_builds_without_a_changed_variable_are_comparable(self):
        pair = self.recomp_pair(right="0", **{"identity.larp_sha256": SHA["larp_b"], "metrics.fps": 60.0})
        for vary in ((), ("LARP_RECOMP",)):
            with self.subTest(vary=vary):
                code, result, markdown = self.run_case(*pair, vary=vary)
                self.assertEqual(code, 0)
                self.assertEqual(result["metrics"]["fps"]["change"], "improved")
                self.assertNotIn("run-to-run variation", markdown)

    def test_the_same_build_with_the_same_values_is_comparable(self):
        for value in ("0", "1"):
            for vary in ((), ("LARP_RECOMP",)):
                with self.subTest(value=value, vary=vary):
                    code, _, markdown = self.run_case(*self.recomp_pair(value, value), vary=vary)
                    self.assertEqual(code, 0)
                    self.assertIn("run-to-run variation", markdown)

    def test_missing_or_blank_declared_value_is_inconclusive(self):
        field = "env.LARP_RECOMP"
        for value in ("unset", "", " ", None):
            with self.subTest(value=value):
                # Unset is not read as off, on one side or on both.
                result = self.assert_inconclusive(
                    *self.recomp_pair(left=value), vary=("LARP_RECOMP",), missing=(field,))
                self.assertEqual(result["comparability"]["missing"], [{"field": field, "in": ["baseline"]}])
                self.assertEqual(result["varied_env"], [{"name": "LARP_RECOMP", "baseline": None, "candidate": "1"}])
                result = self.assert_inconclusive(
                    *self.recomp_pair(right=value), vary=("LARP_RECOMP",), missing=(field,))
                self.assertEqual(result["comparability"]["missing"], [{"field": field, "in": ["candidate"]}])
                result = self.assert_inconclusive(
                    *self.recomp_pair(left=value, right=value), vary=("LARP_RECOMP",), missing=(field,))
                self.assertEqual(result["comparability"]["missing"][0]["in"], ["baseline", "candidate"])

    def test_zero_and_false_are_declared_values(self):
        for left, right in ((0, 1), (False, True), (True, 1)):
            code, result, _ = self.run_case(*self.recomp_pair(left, right), vary=("LARP_RECOMP",))
            self.assertEqual(code, 0)
            self.assertIs(type(result["varied_env"][0]["baseline"]), type(left))

    def test_declared_variable_that_did_not_vary_is_noted(self):
        code, _, markdown = self.run_case(*self.recomp_pair(right="0"), vary=("LARP_RECOMP",))
        self.assertEqual(code, 0)
        self.assertIn("env.LARP_RECOMP is declared as varied, but is the same in both reports", markdown)
        self.assertIn("run-to-run variation", markdown)


    def test_declaring_a_variable_relaxes_no_other_check(self):
        for field in ("identity.settings_sha256", "identity.options_sha256", "identity.save_sha256",
                      "identity.game_sha256", "extra_args", "scene_id", "host.gpu"):
            with self.subTest(field=field):
                self.assert_inconclusive(
                    *self.recomp_pair(**{field: SHA["other"]}), vary=("LARP_RECOMP",), conflicting=(field,))
        baseline, candidate = self.recomp_pair(status="fail", exit_code=1)
        code, result, markdown = self.run_case(baseline, candidate, vary=("LARP_RECOMP",))
        self.assertEqual(code, 1)
        self.assert_no_verdict(result, markdown)

    def test_declaring_a_variable_keeps_the_upscaler_and_frame_generation_rules(self):
        for key, value, kind in (
            ("LARP_UPSCALER", "fsr", "conflicting"), ("LARP_UPSCALER", "unset", "missing"),
            ("LARP_FRAME_GENERATION", "2x", "conflicting"), ("LARP_FRAME_GENERATION", "unset", "missing"),
        ):
            env = self.env(LARP_RECOMP="1", **{key: value})
            self.assert_inconclusive(
                *self.recomp_pair(env=env), vary=("LARP_RECOMP",), **{kind: (f"env.{key}",)})

    def test_upscaler_and_frame_generation_cannot_be_declared(self):
        path = self.dir / "a.report.json"
        path.write_text(json.dumps(make_report()), encoding="utf-8")
        for name in ("LARP_UPSCALER", "LARP_FRAME_GENERATION", "larp_upscaler", "Larp_Frame_Generation"):
            for names in ((name,), ("LARP_RECOMP", name)):
                with self.subTest(names=names):
                    options = [f"--vary-env={item}" for item in names]
                    code, printed = self.main(path, path, self.dir / "ab", *options)
                    self.assertEqual(code, 3)
                    self.assertIn(f"{name.upper()} must be the same in both runs", printed)
                    self.assertFalse((self.dir / "ab.comparison.json").exists())

    def test_unreviewed_variables_cannot_be_declared(self):
        path = self.dir / "a.report.json"
        path.write_text(json.dumps(make_report()), encoding="utf-8")
        for name in (
            # They change what is rendered, or how it is paced.
            "LARP_UPSCALER_SCALE", "LARP_RESOLUTION", "LARP_SHARPENING", "LARP_FRAME_GENERATOR", "LARP_FG_BACKEND",
            "LARP_DLSS_PRESET", "LARP_DLSS_PATH", "LARP_TEXTURE_DETAIL", "LARP_HDR", "LARP_FRAME_RATE", "LARP_REFLEX",
            # Nothing is known about them.
            "LARP_B", "PATH", "my_password", "LARP_RECOMP_X", "LARP_RECOM", "larp_recomp", "LARP_*",
            # Not names.
            "", " ", "LARP_RECOMP=1", "LARP_RECOMP,LARP_B", " LARP_RECOMP", "1X", r"C:\Users\alice",
        ):
            for names in ((name,), ("LARP_RECOMP", name)):
                with self.subTest(names=names):
                    options = [f"--vary-env={item}" for item in names]
                    code, printed = self.main(path, path, self.dir / "ab", *options)
                    self.assertEqual(code, 3)
                    self.assertIn("not a reviewed experiment variable (only LARP_RECOMP is)", printed)
                    self.assertNotIn("alice", printed)
                    self.assertFalse((self.dir / "ab.comparison.json").exists())
                    self.assertFalse((self.dir / "ab.comparison.md").exists())
        self.assertEqual(self.main(path, path, self.dir / "ab", "--vary-env")[0], 3)

    def test_declared_variables_are_recorded_with_invalid_evidence(self):
        result = self.assert_invalid("", self.recomp_pair()[1], "report_empty", vary=("LARP_RECOMP",))
        self.assertEqual(result["varied_env"], [{"name": "LARP_RECOMP", "baseline": None, "candidate": "1"}])

    def test_private_text_is_redacted_in_declared_values(self):
        for leak, text in self.LEAKS.items():
            with self.subTest(leak=leak):
                code, result, _ = self.run_case(*self.recomp_pair(text, "1"), vary=("LARP_RECOMP",))
                self.assertEqual(code, 0)
                self.assert_no_leak(leak)
                self.assertIn("<", result["varied_env"][0]["baseline"])

    def test_secret_declared_variables_never_show_their_value(self):
        for name in ("LARP_API_KEY", "LARP_TOKEN", "my_password"):
            with self.subTest(name=name):
                baseline, candidate = make_report(), make_candidate(**{"identity.larp_sha256": SHA["larp_a"]})
                baseline["env"][name], candidate["env"][name] = "opensesame now", 90210
                with self.allow(name):
                    code, result, _ = self.run_case(baseline, candidate, vary=(name,))
                self.assertEqual(code, 0)
                self.assertEqual(result["varied_env"], [{"name": name, "baseline": "<TOKEN>", "candidate": "<TOKEN>"}])
                for leak in ("opensesame", "now\"", "90210"):
                    self.assert_no_leak(leak)

    def test_declared_result_is_reproducible(self):
        outputs = set()
        for vary in (("LARP_RECOMP", "LARP_B"), ("LARP_B", "LARP_RECOMP")):
            baseline, candidate = self.recomp_pair()
            baseline["env"]["LARP_B"] = candidate["env"]["LARP_B"] = "x"
            for report in (baseline, candidate):
                report["env"] = dict(reversed(report["env"].items())) if vary[0] == "LARP_B" else report["env"]
            with self.allow("LARP_RECOMP", "LARP_B"):
                code, result, markdown = self.run_case(baseline, candidate, vary=vary)
            self.assertEqual(code, 0)
            # The report files differ in the order of their keys, so in their own hashes.
            for item in result["inputs"].values():
                markdown = markdown.replace(item.pop("report_sha256")[:12], "")
            outputs.add((json.dumps(result), markdown))
        self.assertEqual(len(outputs), 1)
        first = []
        for _ in range(2):
            _, _, markdown = self.run_case(*self.recomp_pair(), vary=("LARP_RECOMP",))
            first.append((self.json_text, markdown))
        self.assertEqual(first[0], first[1])

    # -- documentation --------------------------------------------------------------

    def test_the_documented_examples_are_the_tools_output(self):
        fixed = {"metrics.card_vram_mb": None, "metrics.working_set_mb": None}
        baseline = make_report(**fixed, env=self.env(LARP_RECOMP="0"))
        comparable = make_candidate(**fixed, **{
            "identity.larp_sha256": SHA["larp_a"], "env": self.env(LARP_RECOMP="1"),
            "metrics.fps": 52.0, "metrics.median_ms": 19.2, "metrics.p95_ms": 24.5, "metrics.p99_ms": 42.0,
            "metrics.frames_over_250ms": 1, "metrics.process_vram_mb": 3255.0, "metrics.busy_threads": None,
        })
        inconclusive = make_candidate(**fixed, **{
            "tag": "cand-2", "identity.larp_sha256": SHA["larp_b"], "scene_id": "desert",
            "identity.save_sha256": None,
            "env": self.env(LARP_RECOMP="1", LARP_UPSCALER="fsr", LARP_FRAME_GENERATION="2x", LARP_HDR="1"),
        })
        # The report files' own hashes are placeholders there.
        def without_hashes(text):
            return re.sub(r"\(report [0-9a-f]{12},", "(report,", text)

        document = (support.MEASURE_DIR / "COMPARE.md").read_text(encoding="utf-8")
        examples = re.findall(r"```markdown\n(.*?)```", document, re.DOTALL)
        self.assertEqual(len(examples), 2)
        for candidate, code, example in ((comparable, 0, examples[0]), (inconclusive, 2, examples[1])):
            got, _, markdown = self.run_case(baseline, candidate, vary=("LARP_RECOMP",))
            self.assertEqual(got, code)
            self.assertEqual(without_hashes(markdown), without_hashes(example))

    # -- redaction ------------------------------------------------------------------

    LEAKS = {
        "alice": r"C:\Users\alice\captures\run",
        "projectx": r"D:\projectx\run.csv",
        "bobhome": "/home/bobhome/run.csv",
        "fileserver": r"\\fileserver\share\run",
        "TESTHOST": "run on TESTHOST today",
        "DESKTOP-AB12CD3": "run on DESKTOP-AB12CD3",
        "example.com": "carol@example.com",
        "192.168.1.50": "at 192.168.1.50",
        "ghp_0123456789abcdef": "with ghp_0123456789abcdef0123",
        "hunter2": "access_token=hunter2",
        "opaque.bearer": "Bearer opaque.bearer",
    }

    def assert_no_leak(self, leak):
        markdown = (self.dir / "out" / "ab.comparison.md").read_text(encoding="utf-8")
        for text in (self.json_text, markdown, self.printed):
            self.assertNotIn(leak, text)
            self.assertNotIn(str(self.dir), text)
            self.assertNotIn(self.dir.name, text)

    def test_private_text_is_redacted_in_a_comparison(self):
        for leak, text in self.LEAKS.items():
            with self.subTest(leak=leak):
                fields = {"tag": text, "scene_id": text, "console": text, "extra_args": text, "flags": [text],
                          "evidence": [text], "capture.reason": text, "identity.larp_name": text,
                          "identity.presentmon_version": "2.6.1", "host.gpu": text, "host.driver": text,
                          "env": self.env(LARP_X=text)}
                code, _, _ = self.run_case(make_report(**fields), make_candidate(**fields))
                self.assertEqual(code, 0)
                self.assert_no_leak(leak)

    def test_private_text_is_redacted_in_a_mismatch(self):
        for leak, text in self.LEAKS.items():
            # A driver version may look like an address, so version fields keep theirs.
            driver = "551.86" if leak == "192.168.1.50" else text
            with self.subTest(leak=leak):
                candidate = make_candidate(**{
                    "tag": text, "scene_id": text, "console": text, "extra_args": text, "flags": [text],
                    "host.gpu": text, "host.driver": driver, "host.cpu": text, "host.os": text,
                    "identity.presentmon_version": driver, "env": self.env(LARP_UPSCALER=text, LARP_X=text),
                })
                code, _, _ = self.run_case(make_report(), candidate)
                self.assertEqual(code, 2)
                self.assert_no_leak(leak)

    def test_private_text_is_redacted_in_invalid_evidence(self):
        for leak, text in self.LEAKS.items():
            with self.subTest(leak=leak):
                for report in (make_report(schema=text), make_report(**{text.replace(".", "_"): 1}),
                               make_report(env={text: ["not allowed"]}), make_report(utc=text)):
                    self.assert_invalid(report, make_candidate(), "report_schema_mismatch", schema_ok=False)
                    self.assert_no_leak(leak)

    def test_version_numbers_that_look_like_addresses_are_kept(self):
        _, result, _ = self.run_case(make_report(), make_candidate(**{"host.driver": "32.0.15.609"}))
        self.assertEqual(result["comparability"]["conflicting"][0]["candidate"], "32.0.15.609")

    def test_text_cannot_break_the_markdown(self):
        _, _, markdown = self.run_case(make_report(tag="a\n## Metrics\n| x |"), make_candidate(scene_id="other"))
        self.assertNotIn("\n## Metrics", markdown)

    # -- command line -----------------------------------------------------------------

    def test_bad_arguments_are_a_tool_error(self):
        # argparse's own code is 2, which means inconclusive here.
        for argv in ((), ("a.json",), ("a.json", "b.json"), ("a.json", "b.json", "c.json", "stem"), ("--nope",)):
            with self.subTest(argv=argv):
                self.assertEqual(self.main(*argv)[0], 3)

    def test_inputs_are_not_overwritten(self):
        path = self.dir / "ab.comparison.json"
        text = json.dumps(make_report())
        path.write_text(text, encoding="utf-8")
        code, printed = self.main(path, path, self.dir / "ab")
        self.assertEqual(code, 3)
        self.assertEqual(path.read_text(encoding="utf-8"), text)
        self.assertNotIn(str(self.dir), printed)

    def test_unwritable_output_is_a_tool_error(self):
        path = self.dir / "a.report.json"
        path.write_text(json.dumps(make_report()), encoding="utf-8")
        (self.dir / "file").write_text("", encoding="utf-8")
        code, printed = self.main(path, path, self.dir / "file" / "ab")
        self.assertEqual(code, 3)
        self.assertNotIn(str(self.dir), printed)

    def test_unexpected_exception_is_a_tool_error(self):
        with mock.patch.object(compare, "_run", side_effect=RuntimeError("boom")):
            self.assertEqual(self.main("a", "b", "c")[0], 3)

    def test_reports_are_not_changed_by_the_comparison(self):
        baseline, candidate = make_report(), make_candidate(scene_id="desert")
        before = copy.deepcopy((baseline, candidate))
        compare.check_comparability(baseline, candidate)
        compare.compare_metrics(baseline["metrics"], candidate["metrics"])
        self.assertEqual((baseline, candidate), before)


if __name__ == "__main__":
    unittest.main()
