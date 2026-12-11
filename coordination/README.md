# Native fork coordination

## Mission

Build measurable native-PC execution paths without runtime translation, while preserving the original LARP path as a correctness reference and fallback. The first milestone is one complete native render-pass vertical slice, not a full engine rewrite.

## Roles

- **Kimi / integrator:** architecture, task creation, assignment, interface arbitration, diff review, verification, merge, release and replanning.
- **Claude A / native runtime:** recompilation infrastructure, native resources, command recording and synchronization.
- **Claude B / measurement and shaders:** reproducible A/B tooling, correctness evidence, native HLSL interfaces and shader work.
- **Human developers:** provide hardware captures and arbitrate repository access or product decisions. Kimi launches, resumes and supervises the Claude Code sessions; developers do not relay prompts, pull requests or review results.

Agents do not assign work to themselves and do not merge their own pull requests.

## Source of truth

- `main`: integrated, reviewable state; no direct pushes.
- `coordination/adr/`: binding architecture decisions.
- `coordination/tasks/`: scoped implementation contracts.
- Fork issues: discussion, review requests, blockers and evidence for one task.
- Pull requests: exact proposed changes and verification results.

Upstream `larpcity/larp` remains the compatibility-layer reference. Native-fork planning stays in `Korbleqk/larp`.

## Workflow

1. Kimi creates or revises a task with a fixed base commit, owner, scope and acceptance gates.
2. The assigned agent creates the requested branch and opens a focused pull request.
3. Kimi reviews the actual diff and CI. Hardware evidence is reproduced or independently checked when required.
4. Corrections stay on the same branch until the task is accepted, parked or rejected.
5. After integration, Kimi updates the task graph and issues the next ready tasks.

## Current task graph

| Task | Lane | State | Deliverable | Blocks |
|---|---|---|---|---|
| `NAT-001` | Claude A | Merged (PR #7) | Safe, disabled-by-default recompilation foundation | Native CPU/render entry points |
| `NAT-002` | Claude B | Merged (PR #6) | Redacted, reproducible A/B comparison tooling | Performance acceptance |
| `NAT-003` | Claude A | Merged (PR #11) | Clean-room RAGE architecture atlas with evidence grading | `NAT-004` candidate preflight |
| `NAT-004` | Claude A | Ready after issue #12 activation | Tested diagnostic recorder for exact candidate invocations, queue/thread context and immediate neighbors | Authorized target capture and candidate go/no-go |
| `NAT-005` | Claude B | Review (PR #10) | Cross-vendor GPU/driver identity without adapter guessing | Comparable non-NVIDIA evidence |
| `NAT-006` | Unassigned | Blocked | First bounded native render-pass implementation after complete preflight | First native A/B result |

`NAT-004` is a code-instrumentation task, not another research phase. It reuses the existing diagnostic recorder and adds no runtime switch or native rendering path. After its integration, one authorized target capture and the existing GPU-cost triage will determine whether further observation is justified. `NAT-006` remains blocked until the exact invocation, ABI, resources/bindings, formats, synchronization, fallback and cost gates in the accepted atlas are all satisfied.

## Merge gates

- task and fork issue linked;
- only owned files changed;
- no unrelated formatting or generated output;
- CI and required regression tests pass;
- original path remains available;
- no unverified performance or hardware claim;
- no copyrighted assets or proprietary binaries;
- performance changes include comparable before/after evidence;
- risky experiments can be disabled and reverted cleanly.

## Hardware evidence

Use the same executable base, game build, scene, save, resolution, console profile, upscaler, frame-generation settings, GPU driver and capture duration for A/B runs. Record warmed-cache state separately. Compare median, p95 and p99 frame time, not only average FPS. GPU timestamp runs and normal FPS runs must not be mixed.
