## Native task

- Task: `NAT-xxx`
- Fork issue: #
- Lane: `agent-a` / `agent-b`
- Exact base commit:
- Branch:

## Scope and implementation

<!-- Summarize only the assigned change. List any deviation that Kimi approved. -->

## File ownership and net cost

- Changed files:
- Approximate lines added/removed:
- New dependencies, settings or environment switches:
- New hot-path work:
- New or modified `unsafe` surface:

## Verification actually performed

<!-- List exact commands and results. Do not check boxes for work deferred to CI or hardware. -->

- [ ] Required task tests run locally
- [ ] `cargo test --workspace` run, or not applicable/explicitly deferred
- [ ] `cargo check --workspace --features diagnostics` run, or not applicable/explicitly deferred
- [ ] Hardware validation performed / not required / explicitly deferred

## Performance and correctness evidence

- Baseline and candidate evidence:
- Scene, hardware and settings comparability:
- Median / p95 / p99 impact:
- Visual or functional differences:
- Original-path fallback test:

Infrastructure work with no performance claim must state `No performance claim; infrastructure only.`

## Risk and review decision

- Remaining risks:
- Rollback/disable mechanism:
- Next decision required from Kimi:

## Hygiene

- [ ] Only task-owned files changed
- [ ] Every changed line reviewed by the author
- [ ] No unrelated formatting, generated output or mega-PR bundling
- [ ] No game assets, dumps, proprietary binaries, credentials or private logs
- [ ] Experimental behavior remains disabled by default
