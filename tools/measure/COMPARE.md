# compare.py: a baseline and a candidate, side by side

`compare.py` reads two reports written by `analyze.py` (schema `larp-measure-report@1`, see [ANALYZE.md](ANALYZE.md)),
checks that they measured the same thing, and only then compares their metrics. Python 3.10+, standard library only; no
title, GPU, PresentMon or game file.

```text
python tools/measure/compare.py <baseline report> <candidate report> <output stem> [--vary-env NAME]...
```

It writes `<stem>.comparison.json` (the result) and `<stem>.comparison.md` (a summary of it).

| Exit code | `status` | Meaning |
|---|---|---|
| 0 | `comparable` | Both runs passed and are comparable: the metrics were compared. It does not say the candidate is better. |
| 1 | `invalid` | Invalid evidence: a report is missing, empty, malformed, breaks the schema or contradicts itself, or a run's status is `fail`. |
| 2 | `inconclusive` | A run's status is `inconclusive`, fields are missing or conflict, more than one thing changed, or no metric is in both reports. |
| 3 | none | Tool error: bad arguments (a `--vary-env` name that is not allowed too), or the output could not be written. Ignore any output left from an earlier run. |

Invalid evidence outweighs inconclusive. Only exit code 0 comes with metrics.

## A complete example

This compares one larp build with itself, the native path off and then on. Capture both runs with the same game build,
save, settings, scene and window. Set the upscaler, frame generation and the experiment's variable in the environment,
so the reports record them:

```powershell
$env:LARP_UPSCALER = 'dlss'
$env:LARP_FRAME_GENERATION = 'off'
$env:LARP_RECOMP = '0'   # the baseline run, base-1; '1' for the candidate run, cand-1
```

Make each run's report on the PC that captured it, with every identity file named. Restore the save before each run and
hash that copy, as playing changes it.

```powershell
python tools\measure\analyze.py --summary measure-out\base-1.summary.json `
  --scene-id town --measure-sec 300 --presentmon-exit 0 --presentmon-version 2.6.1 `
  --game <game executable> --save <save> --settings <settings.ini> --options <options.ini>
python tools\measure\analyze.py --summary measure-out\cand-1.summary.json `
  --scene-id town --measure-sec 300 --presentmon-exit 0 --presentmon-version 2.6.1 `
  --game <game executable> --save <save> --settings <settings.ini> --options <options.ini>
python tools\measure\compare.py measure-out\base-1.report.json measure-out\cand-1.report.json measure-out\ab-1 `
  --vary-env LARP_RECOMP
```

To compare two larp builds instead, leave `--vary-env` out and keep the whole environment the same.

## Declaring what the experiment varies

`--vary-env NAME` declares an environment variable that the experiment changes on purpose. The name and both values,
redacted, are written as `varied_env` in the JSON and under *Declared experiment variables* in the Markdown.

- The only name allowed is `LARP_RECOMP`. Any other is a usage error (exit code 3), above all the variables that change
  what is rendered: `LARP_UPSCALER`, `LARP_UPSCALER_SCALE`, `LARP_FRAME_GENERATION`, `LARP_RESOLUTION` and the like. A
  new experiment variable needs a reviewed change of `VARY_ENV_ALLOWED` in `compare.py`.
- Both reports must record a value that is not blank. Unset is never read as off: set `LARP_RECOMP=0` for the baseline.
- It allows that one difference and nothing else. A difference that is not declared is still inconclusive, and the
  `settings.ini` and `options.ini` hashes must still match.

## One change at a time

A delta can only be put down to a change that was the only one. These are comparable:

| larp build | Declared variable | Compares |
|---|---|---|
| same | differs | The variable. |
| differs | same in both, or not declared | The two builds. |
| same | same in both, or not declared | Nothing: run-to-run variation. |

When a declared variable differs and the larp build does too, or more than one declared variable differs, the result is
inconclusive and no metrics are compared.

## What must match

| Field | Rule |
|---|---|
| `scene_id`, `console`, `measure_sec`, `extra_args` | In both reports, and equal. |
| `identity`: game, save, `settings.ini`, `options.ini` hashes | In both reports, and equal. |
| `host`: GPU, driver, CPU, RAM, OS, Windows build | In both reports, and equal. |
| `capture.seconds` | In both reports, at most 2 s apart. |
| `env` | The same variables with the same values, except those declared with `--vary-env`. |
| `env.LARP_UPSCALER` | Also recorded in both. Unset, larp takes whichever upscaler is ready, which the report does not say. |
| `env.LARP_FRAME_GENERATION` | Recorded as `off` (or `0`) in both. Frame generation on both sides is still not a native-rendering comparison. |
| `identity.larp_sha256` | In both reports. It may differ, unless a declared variable does: see above. |
| `identity.presentmon_version`, `presentmon_sha256` | Equal when both reports have them; an absence is only noted. |

Anything missing or in conflict is listed, and makes the result inconclusive. `host.python` is ignored: it is the
analyzer's, not the capture's.

## Metrics

`absolute_delta` is candidate minus baseline, in the metric's `unit`. `percent_change` is that delta as a percentage of
the baseline, or null when the baseline is zero. `change` is:

- `improved`, `regressed` or `unchanged` for `fps` (higher is better), frame times and hitch counts (lower is better);
- `higher`, `lower` or `unchanged` for memory and `busy_threads`, where neither is better.

A metric that either report lacks is listed under `metrics_not_compared`. Nothing is worked out from another metric: a
missing percentile stays missing.

## Limits

- `comparable` means the recorded fields agree. It is not a performance claim, and there is no significance test: one
  capture per side says nothing about run-to-run variation. Repeat the runs, and compare two captures of the *same*
  build to see how far apart they land.
- `analyze.py` does not record whether caches were warm, or changes made in the `F10` menu during a run. Record those
  yourself.
- Paths are redacted to the same placeholder in both reports, so equal path settings (`LARP_DLSS_PATH`) may hide
  different folders. They are listed as `unverified`.
- `analyze.py` reads the GPU and driver from `nvidia-smi`. On other cards they are null, so the result is inconclusive.
- Output is redacted again. Input paths and the value of `extra_args` are never written, and of `env` only the declared
  variables' values. Redaction knows this PC's name and Windows' default machine names, but not another PC's custom
  name: keep names out of tags and scene names, and read the output before attaching it.

## Example summaries

Both are synthetic, made from invented reports: no game was run. `test_compare.py` checks that they are what the tool
writes, apart from the reports' own hashes.

### Comparable

```markdown
# larp measurement comparison

- status: **comparable**
- scene: town, series-s, 300 s
- baseline: base-1 (report aaaaaaaaaaaa, larp 111111111111, run pass)
- candidate: cand-1 (report bbbbbbbbbbbb, larp 111111111111, run pass)

## Declared experiment variables

- LARP_RECOMP: 0 -> 1

## Metrics (candidate against baseline; observations, not gates)

| metric | unit | baseline | candidate | delta | change | reading |
|---|---|---:|---:|---:|---:|---|
| fps | fps | 50.0 | 52.0 | +2 | +4% | improved |
| median_ms | ms | 20.0 | 19.2 | -0.8 | -4% | improved |
| p95_ms | ms | 25.0 | 24.5 | -0.5 | -2% | improved |
| p99_ms | ms | 40.0 | 42.0 | +2 | +5% | regressed |
| max_ms | ms | 80.0 | 80.0 | +0 | +0% | unchanged |
| frames_over_250ms | frames | 0 | 1 | +1 | n/a | regressed |
| frames_over_500ms | frames | 0 | 0 | +0 | n/a | unchanged |
| frames_over_1000ms | frames | 0 | 0 | +0 | n/a | unchanged |
| process_vram_mb | MB | 3100.0 | 3255.0 | +155 | +5% | higher |

## Not compared

- card_vram_mb: missing in baseline and candidate
- working_set_mb: missing in baseline and candidate
- busy_threads: missing in candidate

## Notes

- identity.presentmon_sha256 is not recorded in baseline and candidate

One capture per side, one machine, one scene. The reading column is only the sign of
the delta: it is not a significance test, and not proof that a build is faster.
```

### Inconclusive

```markdown
# larp measurement comparison

- status: **inconclusive**
- baseline: base-1 (report aaaaaaaaaaaa, larp 111111111111, run pass)
- candidate: cand-2 (report cccccccccccc, larp 222222222222, run pass)

## Declared experiment variables

- LARP_RECOMP: 0 -> 1

## No performance conclusion

- the reports are not comparable: see the missing and conflicting fields

## Missing fields

- identity.save_sha256: not in candidate
- env.LARP_HDR: not in baseline

## Conflicting fields

- scene_id: town -> desert
- env.LARP_FRAME_GENERATION: frame generation is not off in candidate
- env.LARP_UPSCALER: different
- identity.larp_sha256: changes together with env.LARP_RECOMP
- env.LARP_RECOMP: changes together with identity.larp_sha256

## Notes

- identity.presentmon_sha256 is not recorded in baseline and candidate

One capture per side, one machine, one scene. The reading column is only the sign of
the delta: it is not a significance test, and not proof that a build is faster.
```

Tests: `python -m unittest discover -s tools/measure/tests -v`.
