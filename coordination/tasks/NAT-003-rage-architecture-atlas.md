# NAT-003 — Clean-room RAGE architecture atlas

- Lane: unassigned until activation (`agent-a` or `agent-b`)
- State: draft; blocked until Kimi explicitly marks the fork issue ready
- Base: assigned by Kimi when the task is activated
- Branch: `native/NAT-003-rage-architecture-atlas`
- Depends on: no runtime dependency; activation waits for an available lane and Kimi's current task graph

## Objective

Build a clean-room architecture atlas that turns external RAGE decompilation knowledge and reverse-engineering-assisted analysis into testable hypotheses for native-PC design. The atlas must distinguish what an external reference suggests from what has actually been observed on the exact target build.

This is a research and documentation task. It does not authorize copying decompiled code, implementing a renderer, or claiming a performance improvement.

## Owned files after activation

- `coordination/research/rage-architecture-atlas.md`
- `coordination/research/rage-atlas-evidence/*.md`

Do not modify runtime code, shaders, build files, workflows, task contracts, existing measurement reports or another task's files. New evidence must be text-only and redacted. Request a scope revision if a proposed experiment requires code changes.

## Reference and clean-room boundary

1. Human maintainers decide which external reference materials may be consulted. The agent must not download, import or commit decompiled source, game files, proprietary SDK material, assets, dumps or credentials.
2. Do not copy decompiled code, pseudocode, expressive constant tables, inline byte sequences or asset data into the repository. Record architectural behavior and relationships in original prose instead.
3. Do not treat another title, platform or RAGE revision as proof of behavior in this target.
4. No access-control circumvention or legal conclusion is part of this task. If reference provenance or permission is unclear, stop and ask Kimi.
5. Use only redacted target observations derived from authorized inputs. No absolute paths, usernames, hostnames, tokens, copyrighted assets or private logs.
6. When a reference is unavailable or a claim cannot be verified, record `unknown`; never fill gaps with plausible-sounding detail.

## Required atlas structure

Create one numbered entry per architectural claim, with stable IDs such as `RAGE-RENDER-001`. Every entry must contain:

- subsystem and architectural question;
- classification: `external-hypothesis`, `target-static-observation`, `target-dynamic-observation` or `target-experiment`;
- original-prose description of the behavior or relationship;
- external-reference provenance at document/version granularity, without copied code;
- exact target build and redacted evidence reference when target-specific;
- confidence: `hypothesis`, `corroborated`, `confirmed` or `disproved`;
- explicit unknowns and an invalidation test;
- possible native-PC design implication;
- performance relevance, stated as a question until measured under the NAT-002 protocol.

Cover at least:

1. render-pass graph and ordering constraints;
2. resource creation, lifetime, aliasing and residency;
3. descriptor/binding model and root-signature equivalents;
4. command recording, submission and CPU/GPU synchronization;
5. worker threads, jobs and frame boundaries;
6. streaming, heaps and allocator behavior;
7. shader/PSO identity and cache boundaries;
8. a candidate minimal native render-pass vertical slice and its correctness oracle.

Clearly separate console-design constraints from choices that may be beneficial on native PC. Do not assume that architectural fidelity improves performance.

## Evidence rules

- One evidence Markdown file per observation or experiment, linked by stable ID from the atlas.
- Record input/build identity, method, redacted observations, limitations and competing interpretations.
- Static signatures can establish identity or instruction-level facts only; they cannot alone prove runtime ordering, frequency or performance.
- External-only claims remain hypotheses even when several external references agree.
- Performance comparisons require the integrated NAT-002 tool and comparable evidence. Otherwise state `No performance verdict.`
- No screenshots, binaries or copied source excerpts are accepted as repository evidence.

## Activation and verification

Before starting, the assigned agent must confirm that Kimi has supplied an exact base commit, changed the issue to `status:ready`, and assigned one lane. The agent must then verify that the task file exists at that base.

For this documentation-only deliverable:

```text
git diff --check
```

Also check every internal link, stable ID, evidence classification and redaction manually. No Rust or game test is claimed unless one was actually run under an approved scope revision.

## Acceptance

- External hypotheses and target observations are never conflated.
- Every target-specific claim has redacted evidence or is explicitly marked unverified.
- Every section identifies unknowns and a way to disprove its claims.
- No copied decompiled implementation, proprietary data or private path is present.
- The atlas proposes a minimal native vertical slice with correctness and fallback criteria, not a wholesale engine rewrite.
- No performance claim is made without NAT-002 evidence.
- Kimi can use the atlas to write a bounded NAT-004 implementation contract without reinterpreting ambiguous research.

## Review decision

Kimi will accept, request evidence corrections or reject individual atlas entries. Acceptance of the atlas does not approve native implementation, enable an experimental path or establish a performance result. Kimi will define NAT-004 only after selecting the smallest useful vertical slice.
