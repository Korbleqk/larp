# RAGE-EVIDENCE-003 — color-LUT native-pass correctness and fallback plan

- Evidence ID: `RAGE-EVIDENCE-003`
- Classification: `target-experiment`
- Confidence: `hypothesis`
- Status: **not run**; no implementation authorized by this document
- Exact target SHA-256: unknown
- Baseline LARP commit: unknown; must be recorded
- Candidate LARP commit: unknown; must be recorded
- Performance: **No performance verdict.**

## Candidate boundary

The proposed candidate is one color-LUT output operation identified by `RAGE-CANDIDATE-001`. It is accepted only if `RAGE-EVIDENCE-002` establishes one bounded invocation with deterministic inputs and outputs. The native path must own all resource uploads needed by the pass, input/LUT/output descriptors, shader and PSO state, commands, transitions and required synchronization. It must not call the compatibility renderer or shader translator inside that pass.

This is not a proposal to port temporal filtering, upscaling, exposure, UI, streaming or neighboring passes. If the observed operation includes those responsibilities, the candidate is rejected or returned to Kimi for a new scope decision.

## Differential correctness method

1. Run the exact same target build, LARP build, scene/save, settings and candidate invocation through fallback and native paths. Debug-only capture may be enabled for this correctness phase.
2. Capture anonymized metadata for the candidate's input, LUT and output immediately around the pass: generation ID, format, dimensions, state and pass neighbors. Compare these before comparing pixels.
3. Read back fallback and native output for the same invocation. Use temporary external capture storage; do not commit images, binaries, asset bytes or raw dumps.
4. Record per-channel error summaries and any mismatched region using redacted numeric coordinates only. Check alpha, HDR range, NaN/Inf and color-space interpretation where applicable.
5. Check that preceding and succeeding pass results and resource states are unchanged. A correct candidate image with state leakage is a failure.
6. Repeat across representative static and changing inputs, and across each supported format/layout. Unsupported cases must take fallback rather than being silently approximated.

## Acceptance criteria to pre-register

- Deterministic fixed-point paths should seek exact output equality. If an observed operation permits rounding differences, NAT-004 must define and justify per-format absolute/relative error budgets **before** candidate comparison.
- No tolerance may be widened after viewing candidate output. Any revision requires a new reviewed criterion and rerun of baseline evidence.
- No unexplained region mismatch, NaN/Inf introduction, missing alpha handling, dimension/format mismatch, validation error or neighboring-pass change is accepted.
- The same checks must pass on each hardware/vendor configuration claimed as supported. Synthetic shader compilation is not hardware correctness evidence.

## Fallback and abort behavior

The experiment is default off. Before enabling the native pass, verify the complete target and interception preconditions. On any mismatch, leave the entire pass on fallback. At runtime, fall back for an unsupported format/layout, incomplete resource set, unexpected invocation shape or unverified lifetime. PSO creation/validation failure, device removal or inability to preserve resource states aborts native activation rather than producing a partial native frame.

Fallback does not excuse a crash or device removal after native work has begun; those are correctness failures requiring the path to remain disabled pending review. No fallback path may mix native output with fallback commands inside the same candidate invocation unless that exact handoff was part of the reviewed design and oracle.

## Limitations and competing interpretations

- Fallback and native paths may have different floating-point contraction or precision; matching appearance alone is insufficient.
- A single frame can hide temporal or residency defects; changing inputs and repeated frames are required.
- Readback can alter timing and synchronization, so this phase cannot measure normal performance.
- Differential equality to LARP establishes equivalence to the existing path, not independent proof against original console output.

No implementation, target observation, image comparison or hardware validation was performed for this revision.
