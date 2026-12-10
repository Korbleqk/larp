# NAT-002 — Reproducible A/B comparison tooling

- Lane: Claude B (`agent-b`)
- State: merged (PR #6)
- Base: `db3710b8945ca0505e30234d21473483e7109966`
- Branch: `native/NAT-002-performance-comparison`

## Objective

Add a standard-library-only comparison tool for two redacted `larp-measure-report@1` files produced by `tools/measure/analyze.py`. It must make native-performance reviews reproducible without starting the game, reading game assets, or exposing private paths.

## Owned files

- `tools/measure/compare.py`
- `tools/measure/COMPARE.md`
- `tools/measure/tests/test_compare.py`
- `tools/measure/tests/support.py` only if shared test support is genuinely required
- `coordination/evidence/.gitkeep`

Do not modify runtime Rust code, `analyze.py`, existing report semantics, workflows or hardware defaults.

## Required behavior

1. Accept exactly two input reports: baseline and candidate, plus an output stem.
2. Validate the schema and both run statuses before comparing. Failed or inconclusive evidence must produce a clear nonzero/inconclusive result, not a performance verdict.
3. Check comparability using fields actually present in the reports: game/build identity, scene, requested measurement window, hardware and relevant settings. Missing or conflicting fields must be listed and make the comparison inconclusive rather than guessed.
4. Compare only metrics present and comparable in both inputs. Preserve units and distinguish absolute delta from percentage change.
5. Include frame-time percentiles when available; do not reconstruct unavailable percentiles from averages.
6. Never treat frame generation or different upscaler/settings as an equivalent native-rendering comparison.
7. Write a redacted JSON result and concise Markdown summary beside the output stem. No absolute input paths, usernames, hostnames or tokens.
8. Exit codes distinguish valid comparison, invalid evidence and inconclusive comparability. Document them.
9. Reuse existing report terminology and schema definitions instead of inventing a competing measurement format.

## Tests

Use synthetic reports only. Cover at least:

- valid identical reports;
- valid improvement and regression with correct delta signs;
- missing metrics;
- schema mismatch;
- failed/inconclusive input;
- scene, build, hardware and settings mismatch;
- frame-generation/upscaler mismatch;
- redaction of paths and hostnames;
- empty or malformed JSON.

Run and report:

```text
python -m unittest tools.measure.tests.test_compare -v
python -m unittest discover -s tools/measure/tests -v
```

## Acceptance

- No game or GPU is required by the tool or its tests.
- No performance conclusion is produced from invalid or incomparable evidence.
- Existing `analyze.py` tests remain unchanged and passing.
- Documentation gives a complete baseline/candidate example and explains the output's limits.
- The PR includes two synthetic example summaries, not real game logs or private data.

## Next use

After integration, this tool will be the required evidence format for the first native-pass A/B pull request. Hardware capture instructions remain a separate later task.
