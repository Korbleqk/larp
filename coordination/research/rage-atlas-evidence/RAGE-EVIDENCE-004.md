# RAGE-EVIDENCE-004 — native-pass A/B performance plan

- Evidence ID: `RAGE-EVIDENCE-004`
- Classification: `target-experiment`
- Confidence: `hypothesis`
- Status: **not run**; starts only after accepted correctness evidence
- Exact target SHA-256: unknown
- Baseline/candidate LARP identity: one identical binary hash required for the native off/on experiment
- Performance: **No performance verdict.**

## Question

Does bypassing translation for the complete candidate pass improve reproducible frame-time distribution or hitches without a correctness, memory or GPU-time regression? A native-looking implementation, higher average FPS in one run or lower CPU time alone is not sufficient.

## Required capture protocol

1. Use the same authorized target executable, LARP binary, save copy, scene, settings, resolution, console profile, GPU, driver, OS build and capture window on both sides.
2. Record upscaler explicitly and disable frame generation on both sides. Restore and hash the save copy before each run.
3. Change only the reviewed native experiment switch. If the existing `LARP_RECOMP` switch governs the slice, set it explicitly to `0` for baseline and `1` for candidate and declare only that variable to NAT-002. Any new variable requires prior review and comparison-tool support.
4. Record cache state separately. Do not compare a cold candidate with a warm baseline. Shader compilation and first-use PSO creation belong in a separately labelled warmup/cold-cache experiment.
5. Keep correctness readback and debug validation out of ordinary performance runs. GPU timestamp/instrumented captures are separate and must not be mixed with PresentMon frame-time runs.
6. Produce `larp-measure-report@1` files with the integrated analyzer. For non-NVIDIA or ambiguous hosts, use the explicit host identity mechanism once NAT-005 is integrated; never guess the rendering adapter.
7. Compare with `tools/measure/compare.py`. Only exit code `0` supplies metric deltas. Invalid or inconclusive output remains attached as a negative/incomplete result, never relabelled as improvement.

The intended command shape, after real report paths exist, is:

```text
python tools/measure/compare.py <baseline.report.json> <candidate.report.json> <output-stem> --vary-env LARP_RECOMP
```

## Repetition and variability

- Capture repeated baseline and candidate runs, not just one pair.
- First compare two captures of the same configuration to estimate run-to-run spread.
- Report each run and the distribution; do not select the best candidate run.
- Treat overlapping variability as inconclusive for a benefit claim. NAT-002 labels metric direction but does not provide statistical significance.

## Metrics and interpretation

- Primary questions: median, p95 and p99 frame time and hitch counts.
- Secondary observations: FPS, process/card VRAM, working set and busy threads when present.
- Use separate GPU timing to ask whether cost moved to the GPU; do not infer GPU time from PresentMon.
- Record native-pass invocation count and unsupported/fallback count for every run. A candidate that silently falls back is not evidence of native performance.
- A crash, device removal, correctness regression or unexpected fallback invalidates the affected run.

## Decision outcomes

- **Reproducible benefit with correctness:** consider one further bounded pass through a new task; do not broaden the current PR.
- **No measurable benefit:** keep native path disabled, record the negative result and reconsider whether the pass is frequent or costly enough.
- **Regression or inconclusive evidence:** make no performance claim; diagnose only within a separately scoped task.
- **Negligible candidate cost:** stop the slice even if its implementation is correct.

No target, GPU or performance run was performed for this revision.
