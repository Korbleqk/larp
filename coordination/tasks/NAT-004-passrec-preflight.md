# NAT-004 — Candidate invocation preflight recorder

- Lane: Claude A (`agent-a`)
- State: ready only when fork issue #12 carries `status:ready` and `agent-a`
- Base: exact integrated commit supplied by Kimi in fork issue #12 at activation; this task file must exist at that commit
- Branch: `native/NAT-004-passrec-preflight`
- Depends on: accepted NAT-003 atlas; no runtime native path is enabled by this task

## Objective

Extend the existing diagnostic pass recorder so a real capture can identify one candidate shader invocation, its queue/recording context and its immediate recorded neighbors. The deliverable is capture-ready, tested diagnostic code, not a native render pass and not a performance result.

This is the first bounded code step toward `RAGE-CANDIDATE-001`. It does not complete the atlas preflight: ABI, complete resources/bindings, formats, synchronization and isolated cost remain unknown unless independently observed later.

## Owned files after activation

- `crates/larp-gpu/src/passrec.rs`
- `crates/larp-gpu/src/draw.rs`
- `crates/larp-gpu/src/queue.rs`

Keep tests inside an owned Rust module. Do not modify shader translation, pipeline creation, resource/descriptor internals, `cardzones.rs`, build files, workflows, environment documentation or another task's files. Stop and request a contract revision if the required data cannot be obtained inside these files.

## Required behavior

1. Reuse the existing `diagnostics` feature and `LARP_RECORD` selection. Add no environment variable, options switch, generic telemetry framework or always-on hot-path work.
2. For every selected invocation, record the full matched program hash and a process-local monotonically increasing invocation ordinal. Preserve the existing command-list, frame and submission correlation. A pointer or reused address is not an identity.
3. Associate the actual submitting queue class and a pseudonymous recording-thread identifier. The thread identifier must be stable only within the process, assigned through a bounded mapping, and must not expose a raw OS thread ID, pointer, username or host data. Mapping overflow must produce `unknown`, never alias two distinct threads to one pseudonym. If recording and submitting threads differ, keep both roles distinct; never infer one from the other.
4. Record the immediate preceding and following recorded command boundary in the same command list: command kind and full pipeline/program hash when already available. Use explicit `unknown` for commands or identities not covered by the existing hooks. Never claim a complete render graph, invent a neighbor across lists, or add a broad command-tracing system.
5. Keep all stage hashes associated with the selected pipeline when already available. Do not invent a complete PSO key from partial state and do not label the resulting metadata a complete PSO identity.
6. Bound all new queues, maps and histories. Candidate ordinals and pseudonymous IDs must be deterministic for the same event order, and concurrent recording must not duplicate an ordinal.
7. Write only redacted text metadata through the existing recorder. No raw asset, shader container, constant payload, absolute path, private log, game dump or binary may enter Git.

A missing observation must remain `unknown`; absence of evidence is not evidence of absence.

## Explicit non-goals

- No native shader, replacement draw/dispatch, detour, title ABI declaration or fallback policy.
- No change to rendering, submission ordering, resource lifetime or synchronization behavior.
- No new neighbor hooks beyond what the owned files already expose without a reviewed scope revision.
- No external decompilation research, target reverse engineering or hardware claim in this PR.
- No complete preflight, correctness, FPS or GPU-cost verdict.

## Verification

Run the repository toolchain and at minimum:

```text
cargo test -p larp-gpu --features diagnostics
cargo check -p larp --features diagnostics
git diff --check
```

Add focused regression tests for:

- unique monotonic candidate ordinals under concurrent allocation;
- stable pseudonymous thread mapping without raw OS identifiers;
- previous/next neighbors at list boundaries, with `unknown` rather than cross-list inference;
- multiple candidate invocations in one list and preservation of full hashes;
- disabled recording producing no candidate metadata;
- redaction and bounded-history behavior where practical.

Inspect `git status --short` after any formatting and revert unrelated churn. Report exact commands, counts, head SHA and remaining capture gaps. Do not claim a game or hardware run unless Kimi separately authorizes and supplies one.

## Acceptance

- Only the three owned files change and both required CI checks pass.
- Default rendering behavior is unchanged; metadata exists only in the existing diagnostic recording path.
- A capture can answer: which full program hash, which occurrence, which list/frame/submission, which actual queue, which pseudonymous recording thread, and which immediate recorded neighbors or explicit unknowns.
- Tests cover identity, concurrency, boundaries and redaction without proprietary input.
- No native implementation, complete-preflight or performance claim is made.

After integration, the next action is one authorized target capture using this recorder plus the existing GPU-cost triage. Kimi will then either close the candidate or write a further bounded observation/implementation contract. A later native implementation remains blocked until every atlas preflight gate is satisfied.
