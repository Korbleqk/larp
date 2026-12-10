# RAGE-EVIDENCE-002 — target graph, resource and synchronization observation plan

- Evidence ID: `RAGE-EVIDENCE-002`
- Classification: `target-experiment`
- Confidence: `hypothesis`
- Status: **not run**; requires a separately authorized observation scope
- Exact target SHA-256: unknown
- LARP commit for the observation: unknown; must be recorded before execution
- Scene/save/settings identity: unknown; hashes must be recorded without committing inputs
- Performance: **No performance verdict.**

## Questions

This plan supports `RAGE-RESOURCE-002`, `RAGE-COMMAND-001` and `RAGE-JOBS-001`, and tests the boundaries proposed in `RAGE-RENDER-001`, `RAGE-RENDER-002` and `RAGE-SYNC-001`.

1. Does the color-LUT candidate execute, and what are its immediate producers and consumers?
2. What resources, formats, dimensions, states and lifetimes cross that boundary?
3. Which queue and command-list/submission contain it?
4. Which CPU threads prepare and record it, and which frame/fence completes it?
5. Are resources aliased, reused across frames or consumed by another pass?

## Method

1. Record the authorized executable's full SHA-256, LARP binary hash, scene/save hash, relevant settings hashes and redacted host identity. Stop if any identity is ambiguous.
2. Use safe static identification to locate candidate routines on that exact build. Record only redacted identity and instruction-level facts needed for the boundary; static evidence cannot establish dynamic behavior.
3. Observe the existing LARP fallback in one fixed scene. Use approved external capture/instrumentation and temporary debug hooks only under a revised task scope. No game binary, capture, screenshot or raw log enters the repository.
4. For each candidate invocation, record anonymized sequential resource IDs, anonymized thread IDs, frame index, queue, event order, formats, dimensions, resource states and completion dependencies. Addresses, usernames, hostnames and absolute paths are excluded.
5. Repeat with a second deterministic camera/view condition if the first view does not invoke the pass or suggests temporal reuse. A missing pass is a negative result, not permission to invent a boundary.
6. Reduce observations to a text table: event, predecessor, successor, resource ID, state in/out, queue, thread ID, frame and completion ID. Review redaction before attaching it here.

## Required observations before implementation

- One unambiguous candidate entry and exit, including the ABI needed for safe interception.
- Complete input, LUT and output set, with mutability and state before/after.
- Any aliases, cross-frame uses, readback and external owners.
- Actual record/submission order and the distinction between CPU order and GPU execution order.
- Invocation multiplicity per frame and behavior when settings change.
- Enough repeated observations to distinguish stable rules from a single-frame coincidence.

## Limitations and competing interpretations

- API call order may differ from GPU execution order.
- An anonymized resource ID may hide address reuse unless lifetime generations are recorded.
- A pass may be fused, split or conditionally skipped; a source filename does not decide which.
- Instrumentation can change scheduling and timing. It may establish order and dependencies, not normal performance.
- One scene cannot prove universal behavior. Unsupported cases must retain fallback.

## Invalidation outcomes

- No candidate invocation: mark `RAGE-CANDIDATE-001` `disproved` for the tested scene and do not implement it.
- Multiple incompatible operations at the boundary: narrow the candidate only through a new reviewed contract or reject it.
- Unresolved aliases/lifetimes: keep the original path and record the boundary as unsafe.
- Cross-frame ownership: reject single-frame reuse and reassess synchronization.
- Additional pass dependencies: stop rather than expanding NAT-004 into a multi-pass rewrite.

No observation was performed for this revision. No performance or correctness claim is made.
