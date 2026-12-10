# NAT-001 — Safe recompilation foundation

- Lane: Claude A (`agent-a`)
- State: merged (PR #7)
- Base: `db3710b8945ca0505e30234d21473483e7109966`
- Branch: `native/NAT-001-recomp-foundation`
- Reference: branch `reference/recomp-skeleton`, commit `509ab712248c6e015190dff87965b4e0bd23b8e5`

## Objective

Port the useful recompilation infrastructure from the reference experiment onto current `main`, with safety corrections and focused tests. This task establishes reliable interception points; it does not implement a native renderer or promise faster gameplay.

## Owned files

- `Cargo.toml`
- `Cargo.lock`
- `apps/larp/Cargo.toml`
- `apps/larp/src/run.rs`
- `crates/larp-recomp/**`

Do not modify `larp-gpu`, `larp-hle`, `larp-loader`, shaders, launchers or workflows. If current `main` requires such a change, stop and request a scope revision.

## Required behavior

1. Add a `larp-recomp` crate with explicit Windows/x64 gating and workspace lint compliance.
2. Verify executable build identity, target bounds and expected instruction bytes before patching.
3. Preserve the Windows x64 ABI, including register, stack, unwind and return-address expectations.
4. Keep all behavior disabled by default. The temporary `LARP_RECOMP` experiment switch may be retained only as an opt-in with a documented removal/promotion plan.
5. Verify every target of a subsystem before installing any of its detours.
6. An installation failure must not silently continue with a partially installed subsystem. Implement rollback or fail closed before title threads start, with a clear diagnostic.
7. Avoid permanent writable-and-executable mappings where practical; document and test the chosen protection transitions.
8. The allocator replacements in the reference may be ported as the first subsystem, but they are instrumentation/interception work only. Do not claim that they eliminate resource copies.
9. Keep the original code path available when the experiment is off or rejected before patching.

## Non-goals

- No native descriptor, memory, command-list or renderer redesign.
- No new subsystem beyond the bounded memory example.
- No performance flag enabled by default.
- No broad refactor of the existing detour implementation.
- No game-derived fixtures or proprietary executable content beyond minimal signatures already needed for safe identification.

## Tests

At minimum:

- default-off behavior;
- jump encoding and range failures;
- target-bounds and prologue mismatch rejection;
- subsystem preverification before mutation;
- partial-install failure handling;
- ABI transfer with representative integer arguments and return values;
- effective size/alignment behavior if the memory example is retained.

Run and report honestly:

```text
cargo test -p larp-recomp
cargo check -p larp
cargo test -p larp-loader
```

The pull request must also leave full workspace CI enabled.

## Acceptance

- No behavior change when disabled.
- No unreviewed change outside owned files.
- No silent partial installation.
- Unsafe operations have precise safety contracts.
- Tests cover failure paths, not only successful detours.
- The PR states net lines, new hot-path work, `unsafe` surface and any deviation from the reference experiment.

## Review decision

Kimi will decide after this PR whether the infrastructure is suitable for native-pass entry points. A merge is not approval to enable it by default.
