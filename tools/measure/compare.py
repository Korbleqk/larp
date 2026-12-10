#!/usr/bin/env python3
"""Compare two ``larp-measure-report@1`` files: a baseline and a candidate.

Both reports come from ``analyze.py``.  This tool validates them, checks that
they measured the same thing, and only then compares their metrics.  It writes
``<stem>.comparison.json`` and ``<stem>.comparison.md``.

It uses only the Python standard library and reads only the two reports and
``report.schema.json``: no title, GPU, capture or game file.

Exit codes: 0 comparable, 1 invalid evidence (unreadable report, schema
mismatch or failed run), 2 inconclusive (an inconclusive run, or reports that
are not comparable), 3 tool error (bad arguments, output not written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import analyze

SCHEMA_ID = "larp-measure-comparison@1"
REPORT_SCHEMA_PATH = Path(__file__).resolve().parent / "report.schema.json"
EXIT_ERROR = 3
EXIT_FOR_STATUS = {"comparable": 0, "invalid": 1, "inconclusive": 2}
ROLES = ("baseline", "candidate")

# Must be present in both reports, with the same value.
MATCHED_FIELDS = (
    "scene_id",
    "console",
    "measure_sec",
    "extra_args",
    "identity.game_sha256",
    "identity.save_sha256",
    "identity.settings_sha256",
    "identity.options_sha256",
    "host.gpu",
    "host.driver",
    "host.cpu",
    "host.ram_bytes",
    "host.os",
    "host.windows_build",
)
# The larp build may be what is being compared: both reports must name theirs, but they may differ.
BUILD_FIELD = "identity.larp_sha256"
# Optional in a report: a conflict counts, an absence is only noted.
OPTIONAL_FIELDS = ("identity.presentmon_version", "identity.presentmon_sha256")
# A report records the upscaler and frame generation only as these variables, which win over settings.ini.
# Unset, the upscaler is whichever is ready at run time, and frame generation is whatever the F10 menu left.
UPSCALER_ENV = "LARP_UPSCALER"
FRAME_GENERATION_ENV = "LARP_FRAME_GENERATION"
FRAME_GENERATION_OFF = ("off", "0")
# Never an experiment variable: these decide whether the runs render the same frames at all.
FIXED_ENV = (UPSCALER_ENV, FRAME_GENERATION_ENV)
# All that --vary-env accepts. Adding a name needs a review that it changes nothing about what is rendered.
VARY_ENV_ALLOWED = ("LARP_RECOMP",)
# How far apart two captures of the same window may be; analyze.py allows the same shortfall.
SECONDS_TOLERANCE = 2.0

# (metric, unit, which direction is better; None where neither is)
METRICS = (
    ("fps", "fps", "higher"),
    ("median_ms", "ms", "lower"),
    ("p95_ms", "ms", "lower"),
    ("p99_ms", "ms", "lower"),
    ("max_ms", "ms", "lower"),
    ("frames_over_250ms", "frames", "lower"),
    ("frames_over_500ms", "frames", "lower"),
    ("frames_over_1000ms", "frames", "lower"),
    ("card_vram_mb", "MB", None),
    ("process_vram_mb", "MB", None),
    ("working_set_mb", "MB", None),
    ("busy_threads", "threads", None),
)

_SECRET_NAME = r"(?:token|secret|passwd|password|api[_-]?key)"
_SECRET_RE = re.compile(
    r"(?i)\bbearer\s+\S+"
    r"|\b(?:gh[pousr]_|github_pat_|glpat-|xox[a-z]-|sk-)[\w-]{8,}"
    r"|\beyJ[\w-]+\.[\w-]+\.[\w-]*"
    rf"|\b[\w-]*{_SECRET_NAME}[\w-]*\s*[=:]\s*\S+"
)
# Windows' default machine names: analyze.redact only knows the name of the PC it runs on.
_MACHINE_RE = re.compile(r"\b(?:(?:DESKTOP|LAPTOP)-[A-Z0-9]{7}|WIN-[A-Z0-9]{11})\b")
_PLACEHOLDER_RE = re.compile(r"<(?:USER|PATH|UNC|EMAIL|IP|HOST)>")


def clean(value, *, redact_ip: bool = True):
    """Redact one string before it is written; the reports' own redaction is not relied on."""
    if not isinstance(value, str):
        return value
    out = _SECRET_RE.sub("<TOKEN>", value)
    out = _MACHINE_RE.sub("<HOST>", out)
    return analyze.redact(out, redact_ip=redact_ip)


# ---------------------------------------------------------------------------
# Reading and validating one report.
# ---------------------------------------------------------------------------

def _is_number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


_TYPES = {
    "object": lambda value: isinstance(value, dict),
    "array": lambda value: isinstance(value, list),
    "string": lambda value: isinstance(value, str),
    "boolean": lambda value: isinstance(value, bool),
    "null": lambda value: value is None,
    "number": _is_number,
    "integer": lambda value: _is_number(value) and value == int(value),
}


def schema_problem(instance, schema: dict, root: dict, path: str = "$") -> str | None:
    """Return where ``instance`` breaks ``schema``, or None.

    Covers the keywords report.schema.json uses.  The answer names the place and
    the rule, never the value: that could be private.
    """
    if "$ref" in schema:
        target = root
        for part in schema["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        return schema_problem(instance, target, root, path)
    if "anyOf" in schema:
        if all(schema_problem(instance, branch, root, path) for branch in schema["anyOf"]):
            return f"{path}: matches no allowed form"
        return None
    if "const" in schema and instance != schema["const"]:
        return f"{path}: expected {schema['const']}"
    if "enum" in schema and (isinstance(instance, bool) or instance not in schema["enum"]):
        return f"{path}: not an allowed value"
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_TYPES[name](instance) for name in names):
            return f"{path}: wrong type"
    if isinstance(instance, dict):
        for key in schema.get("required", ()):
            if key not in instance:
                return f"{path}: missing property {key}"
        properties = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in properties:
                problem = schema_problem(value, properties[key], root, f"{path}.{key}")
            elif extra is False:
                problem = f"{path}: unexpected property"
            elif isinstance(extra, dict):
                problem = schema_problem(value, extra, root, f"{path}.*")
            else:
                problem = None
            if problem:
                return problem
    if isinstance(instance, list) and "items" in schema:
        for index, item in enumerate(instance):
            problem = schema_problem(item, schema["items"], root, f"{path}[{index}]")
            if problem:
                return problem
    if isinstance(instance, str):
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            return f"{path}: wrong format"
        if len(instance) < schema.get("minLength", 0):
            return f"{path}: too short"
    if "minimum" in schema and _is_number(instance) and instance < schema["minimum"]:
        return f"{path}: below the minimum"
    return None


def _reject_constant(name: str):
    raise ValueError(f"{name} is not JSON")


def load_report(path: Path, schema: dict) -> tuple[dict | None, str | None, str | None]:
    """Return (report, SHA-256 of the file, problem); the report is None when it is not usable."""
    try:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        text = analyze.read_text(path)
    except OSError:
        return None, None, "report_unreadable"
    if not text.strip():
        return None, digest, "report_empty"
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return None, digest, "report_malformed_json"
    problem = schema_problem(data, schema, schema)
    if problem:
        return None, digest, f"report_schema_mismatch ({problem})"
    if data["exit_code"] != analyze.EXIT_FOR_STATUS[data["status"]]:
        return None, digest, "report_inconsistent (status and exit_code disagree)"
    if data["status"] == "pass" and data["capture"]["valid"] is not True:
        return None, digest, "report_inconsistent (status is pass, but the capture is not valid)"
    return data, digest, None


# ---------------------------------------------------------------------------
# Comparability.
# ---------------------------------------------------------------------------

def _get(report: dict, field: str):
    value = report
    for part in field.split("."):
        value = value[part]
    return value


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _absent(field: str, value) -> bool:
    if field == "extra_args":
        # An empty string records that there were none.
        return value is None
    if field == "measure_sec":
        return not value
    return _blank(value)


def _same_env(left, right) -> bool:
    # JSON's true is not its 1.
    return left == right and isinstance(left, bool) == isinstance(right, bool)


def describe_varied(vary_env: tuple[str, ...], reports: list[dict | None]) -> list[dict]:
    """The declared variables with their redacted values; null where a report has none."""
    described = []
    for name in vary_env:
        item = {"name": clean(name)}
        for role, report in zip(ROLES, reports):
            value = None if report is None else report["env"].get(name)
            if _blank(value):
                item[role] = None
            elif re.search(_SECRET_NAME, name, re.IGNORECASE):
                item[role] = "<TOKEN>"
            else:
                item[role] = clean(value)
        described.append(item)
    return described


def check_comparability(baseline: dict, candidate: dict, vary_env: tuple[str, ...] = ()) -> dict:
    matched: list[str] = []
    missing: list[dict] = []
    conflicting: list[dict] = []
    unverified: list[str] = []
    notes: list[str] = []
    pair = (baseline, candidate)

    def absent_in(field: str) -> list[str]:
        return [role for role, report in zip(ROLES, pair) if _absent(field, _get(report, field))]

    def check_equal(field: str, *, show: bool = True) -> None:
        left, right = (_get(report, field) for report in pair)
        if left == right:
            matched.append(field)
            if isinstance(left, str) and _PLACEHOLDER_RE.search(left):
                unverified.append(field)
            return
        item = {"field": field}
        if show:
            redact_ip = field.split(".")[-1] not in analyze._VERSION_KEYS
            for role, value in zip(ROLES, (left, right)):
                item[role] = clean(value, redact_ip=redact_ip)
        conflicting.append(item)

    for field in MATCHED_FIELDS:
        absent = absent_in(field)
        if absent:
            missing.append({"field": field, "in": absent})
        else:
            # Free text: name the field, keep the value in the reports.
            check_equal(field, show=field != "extra_args")

    absent = absent_in(BUILD_FIELD)
    if absent:
        missing.append({"field": BUILD_FIELD, "in": absent})

    for field in OPTIONAL_FIELDS:
        absent = absent_in(field)
        if absent:
            notes.append(f"{field} is not recorded in {' and '.join(absent)}")
        else:
            check_equal(field)

    absent = absent_in("capture.seconds")
    if absent:
        missing.append({"field": "capture.seconds", "in": absent})
    else:
        left, right = (_get(report, "capture.seconds") for report in pair)
        if abs(left - right) > SECONDS_TOLERANCE:
            conflicting.append({"field": "capture.seconds", "baseline": left, "candidate": right})
        else:
            matched.append("capture.seconds")

    # Environment values stay in the reports, except the declared ones: only the names are listed.
    envs = [report["env"] for report in pair]
    explicit = {*FIXED_ENV, *vary_env}
    varied: list[str] = []
    for key in sorted(set(envs[0]) | set(envs[1]) | explicit):
        field = f"env.{clean(key)}"
        if key in explicit:
            # Unset and blank are not guessed to mean off, or any other default.
            absent = [role for role, env in zip(ROLES, envs) if _blank(env.get(key))]
        else:
            absent = [role for role, env in zip(ROLES, envs) if key not in env]
        if absent:
            missing.append({"field": field, "in": absent})
        elif key == FRAME_GENERATION_ENV:
            enabled = [
                role for role, env in zip(ROLES, envs)
                if str(env[key]).strip().lower() not in FRAME_GENERATION_OFF
            ]
            if enabled:
                conflicting.append({"field": field, "reason": f"frame generation is not off in {' and '.join(enabled)}"})
            else:
                matched.append(field)
        elif _same_env(envs[0][key], envs[1][key]):
            matched.append(field)
            if isinstance(envs[0][key], str) and _PLACEHOLDER_RE.search(envs[0][key]):
                unverified.append(field)
            if key in vary_env:
                notes.append(f"{field} is declared as varied, but is the same in both reports")
        elif key in vary_env:
            varied.append(field)
        else:
            conflicting.append({"field": field})

    # One thing may change. With two, no delta can be put down to either.
    builds = [_get(report, BUILD_FIELD) for report in pair]
    changed = list(varied)
    if None not in builds and builds[0] != builds[1]:
        changed.insert(0, BUILD_FIELD)
    if len(changed) > 1:
        for field in changed:
            others = " and ".join(other for other in changed if other != field)
            conflicting.append({"field": field, "reason": f"changes together with {others}"})
    if not (changed or missing or conflicting):
        notes.append("both reports measure the same larp build: any difference is run-to-run variation")
    csv_hash = baseline["source"]["csv_sha256"]
    if csv_hash is not None and csv_hash == candidate["source"]["csv_sha256"]:
        notes.append("both reports come from the same capture file")
    return {
        "matched": matched,
        "missing": missing,
        "conflicting": conflicting,
        "unverified": unverified,
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# Metrics.
# ---------------------------------------------------------------------------

def _change(delta, better: str | None) -> str:
    if delta == 0:
        return "unchanged"
    if better is None:
        return "higher" if delta > 0 else "lower"
    return "improved" if (delta > 0) == (better == "higher") else "regressed"


def compare_metrics(baseline: dict, candidate: dict) -> tuple[dict, list[dict]]:
    """Return (compared metrics, metrics not compared); nothing is derived from another metric."""
    compared: dict = {}
    skipped: list[dict] = []

    def add(name: str, unit: str, better: str | None, left, right) -> None:
        absent = [role for role, value in zip(ROLES, (left, right)) if value is None]
        if absent:
            skipped.append({"metric": name, "reason": f"missing in {' and '.join(absent)}"})
            return
        lowest = min(left, right)
        if lowest < 0 or (lowest == 0 and unit in ("fps", "ms")):
            skipped.append({"metric": name, "reason": "not a possible measurement"})
            return
        delta = right - left
        compared[name] = {
            "unit": unit,
            "baseline": left,
            "candidate": right,
            "absolute_delta": round(delta, 6),
            "percent_change": None if left == 0 else round(delta / left * 100.0, 3),
            "change": _change(delta, better),
        }

    for name, unit, better in METRICS:
        left, right = baseline.get(name), candidate.get(name)
        if not isinstance(left, dict) and not isinstance(right, dict):
            add(name, unit, better, left, right)
        elif left is None or right is None:
            add(name, unit, better, left, right)
        elif isinstance(left, dict) and isinstance(right, dict):
            stats = [stat for stat in ("min", "median", "max") if stat in left or stat in right]
            if not stats:
                add(name, unit, better, None, None)
            for stat in stats:
                add(f"{name}.{stat}", unit, better, left.get(stat), right.get(stat))
        else:
            skipped.append({"metric": name, "reason": "a single value in one report, min/median/max in the other"})
    return compared, skipped


# ---------------------------------------------------------------------------
# The result.
# ---------------------------------------------------------------------------

def _describe(report: dict | None, digest: str | None, problem: str | None) -> dict:
    described = {"report_sha256": digest, "problem": clean(problem)}
    if report is not None:
        described.update({
            "tag": clean(report["tag"]),
            "utc": report["utc"],
            "status": report["status"],
            "flags": [clean(flag) for flag in report["flags"]],
            "larp_sha256": report["identity"]["larp_sha256"],
            "seconds": report["capture"]["seconds"],
        })
    return described


def compare(loaded: list[tuple[dict | None, str | None, str | None]], vary_env: tuple[str, ...] = ()) -> dict:
    """Build the result from the two ``load_report`` answers, baseline first.

    ``vary_env`` names the environment variables the experiment changes on purpose.
    """
    problems: list[str] = []
    statuses = set()
    for role, (report, _, problem) in zip(ROLES, loaded):
        if report is None:
            problems.append(f"{role}: {clean(problem)}")
            statuses.add("invalid")
        elif report["status"] != "pass":
            problems.append(f"{role}: the run's status is {report['status']}")
            statuses.add("invalid" if report["status"] == "fail" else "inconclusive")

    result = {
        "schema": SCHEMA_ID,
        "status": None,
        "exit_code": None,
        "scene_id": None,
        "console": None,
        "measure_sec": None,
        "inputs": {role: _describe(*item) for role, item in zip(ROLES, loaded)},
        "varied_env": describe_varied(vary_env, [item[0] for item in loaded]),
        "problems": problems,
        "comparability": None,
        "metrics": {},
        "metrics_not_compared": [],
    }
    baseline, candidate = loaded[0][0], loaded[1][0]
    if baseline is not None and candidate is not None:
        comparability = check_comparability(baseline, candidate, vary_env)
        result["comparability"] = comparability
        if comparability["missing"] or comparability["conflicting"]:
            problems.append("the reports are not comparable: see the missing and conflicting fields")
            statuses.add("inconclusive")
        if not statuses:
            metrics, skipped = compare_metrics(baseline["metrics"], candidate["metrics"])
            result["metrics_not_compared"] = skipped
            if metrics:
                result["metrics"] = metrics
                for key in ("scene_id", "console", "measure_sec"):
                    result[key] = clean(baseline[key])
            else:
                problems.append("no metric is present in both reports")
                statuses.add("inconclusive")

    status = "invalid" if "invalid" in statuses else "inconclusive" if statuses else "comparable"
    result["status"] = status
    result["exit_code"] = EXIT_FOR_STATUS[status]
    return result


def _md(value) -> str:
    """One line of text that cannot break a Markdown table or list."""
    return "n/a" if value is None else " ".join(str(value).split()).replace("|", "\\|")


def _signed(value, suffix: str = "") -> str:
    return "n/a" if value is None else f"{value:+g}{suffix}"


def summary_md(result: dict) -> str:
    lines = ["# larp measurement comparison", "", f"- status: **{result['status']}**"]
    if result["metrics"]:
        lines.append(f"- scene: {_md(result['scene_id'])}, {_md(result['console'])}, {result['measure_sec']} s")
    for role in ROLES:
        item = result["inputs"][role]
        lines.append(
            f"- {role}: {_md(item.get('tag'))} (report {_md((item['report_sha256'] or 'n/a')[:12])}, "
            f"larp {_md((item.get('larp_sha256') or 'n/a')[:12])}, run {_md(item.get('status'))})"
        )
        if item.get("flags"):
            lines.append(f"- {role} flags: {_md(', '.join(item['flags']))}")
    lines.append("")

    if result["varied_env"]:
        lines += ["## Declared experiment variables", ""]
        lines += [
            f"- {_md(item['name'])}: {_md(item['baseline'])} -> {_md(item['candidate'])}"
            for item in result["varied_env"]
        ]
        lines.append("")
    if result["problems"]:
        lines += ["## No performance conclusion", ""]
        lines += [f"- {_md(problem)}" for problem in result["problems"]]
        lines.append("")
    comparability = result["comparability"] or {}
    if comparability.get("missing"):
        lines += ["## Missing fields", ""]
        lines += [f"- {_md(item['field'])}: not in {' and '.join(item['in'])}" for item in comparability["missing"]]
        lines.append("")
    if comparability.get("conflicting"):
        lines += ["## Conflicting fields", ""]
        for item in comparability["conflicting"]:
            detail = item.get("reason")
            if detail is None and "baseline" in item:
                detail = f"{_md(item['baseline'])} -> {_md(item['candidate'])}"
            lines.append(f"- {_md(item['field'])}: {_md(detail or 'different')}")
        lines.append("")

    if result["metrics"]:
        lines += [
            "## Metrics (candidate against baseline; observations, not gates)",
            "",
            "| metric | unit | baseline | candidate | delta | change | reading |",
            "|---|---|---:|---:|---:|---:|---|",
        ]
        for name, item in result["metrics"].items():
            lines.append(
                f"| {name} | {item['unit']} | {item['baseline']} | {item['candidate']} | "
                f"{_signed(item['absolute_delta'])} | {_signed(item['percent_change'], '%')} | {item['change']} |"
            )
        lines.append("")
    if result["metrics_not_compared"]:
        lines += ["## Not compared", ""]
        lines += [f"- {item['metric']}: {item['reason']}" for item in result["metrics_not_compared"]]
        lines.append("")
    notes = list(comparability.get("notes") or [])
    notes += [f"{field} is redacted in both reports: equal, but not proof" for field in comparability.get("unverified") or []]
    if notes:
        lines += ["## Notes", ""]
        lines += [f"- {_md(note)}" for note in notes]
        lines.append("")
    lines += [
        "One capture per side, one machine, one scene. The reading column is only the sign of",
        "the delta: it is not a significance test, and not proof that a build is faster.",
        "",
    ]
    return "\n".join(lines)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse exits with 2, which here means inconclusive.
        self.print_usage(sys.stderr)
        self.exit(EXIT_ERROR, f"{self.prog}: {message}\n")


def _vary_env_name(text: str) -> str:
    # Windows does not tell the case of these names apart.
    if text.upper() in FIXED_ENV:
        raise argparse.ArgumentTypeError(f"{text.upper()} must be the same in both runs")
    if text not in VARY_ENV_ALLOWED:
        raise argparse.ArgumentTypeError(f"not a reviewed experiment variable (only {', '.join(VARY_ENV_ALLOWED)} is)")
    return text


def _run(argv: list[str]) -> int:
    parser = _Parser(
        prog="compare.py",
        description=(
            "Compare two larp-measure-report@1 files from analyze.py and write "
            "<stem>.comparison.json plus <stem>.comparison.md. "
            "Exits 0 comparable, 1 invalid evidence, 2 inconclusive, 3 tool error."
        ),
    )
    parser.add_argument("baseline", help="the baseline's report.json")
    parser.add_argument("candidate", help="the candidate's report.json")
    parser.add_argument("output_stem", help="output path without its suffix")
    parser.add_argument(
        "--vary-env", metavar="NAME", action="append", default=[], type=_vary_env_name,
        help="a reviewed environment variable the experiment changes on purpose, set in both runs (repeatable); "
             f"one of: {', '.join(VARY_ENV_ALLOWED)}",
    )
    args = parser.parse_args(argv)
    vary_env = tuple(sorted(set(args.vary_env)))

    inputs = [Path(args.baseline), Path(args.candidate)]
    stem = Path(args.output_stem)
    json_path = stem.with_name(stem.name + ".comparison.json")
    markdown_path = stem.with_name(stem.name + ".comparison.md")
    if {path.resolve() for path in inputs} & {json_path.resolve(), markdown_path.resolve()}:
        print("compare.py: the output would overwrite an input report", file=sys.stderr)
        return EXIT_ERROR

    schema = json.loads(REPORT_SCHEMA_PATH.read_text(encoding="utf-8"))
    result = compare([load_report(path, schema) for path in inputs], vary_env)

    json_path.parent.mkdir(parents=True, exist_ok=True)
    if not analyze.write_report_json(result, json_path):
        print("compare.py: the result could not be written", file=sys.stderr)
        return EXIT_ERROR
    markdown_path.write_text(summary_md(result), encoding="utf-8", newline="\n")
    print(f"compare.py: {result['status']}")
    return result["exit_code"]


def main(argv: list[str]) -> int:
    """Run the comparison; an unexpected exception is a tool error (3), not a verdict."""
    try:
        return _run(argv)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - a tool crash must not look like invalid evidence
        print(f"compare.py: {type(exc).__name__}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
