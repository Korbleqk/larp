# ADR-0001: Native performance is delivered as vertical slices

- Status: accepted
- Date: 2026-12-10
- Owner: Kimi / integrator

## Context

The original title CPU code already executes natively as x86-64. Current costs also come from translating graphics commands and shaders, mirroring console resources and descriptors, tracking memory writes, and reproducing console submission and synchronization behavior.

Replacing isolated functions does not prove that these costs can be removed. Switching graphics APIs or using a general-purpose engine would not automatically remove them either.

## Decision

Native work must be delivered one complete render pass at a time. A native pass owns its resource uploads, descriptors, shaders, pipelines, command recording and synchronization. It does not call the compatibility renderer or shader translator on its hot path.

Unported passes continue through the existing LARP implementation. The native path remains opt-in until correctness and performance gates pass.

The first implementation sequence is:

1. safe recompilation and interception infrastructure;
2. reproducible measurement and correctness evidence;
3. one bounded native pass with direct D3D12 resource and command handling;
4. expansion only when the measured result justifies it.

## Consequences

- Infrastructure-only pull requests must not advertise FPS gains.
- A temporary experiment is not considered a native renderer until the whole pass bypasses translation.
- Shared interfaces are designed and reviewed before parallel implementation.
- A failed or unprofitable slice can be disabled without destabilizing `main`.
- Full asset conversion or migration to Unreal, Unity or Godot is outside this decision.
