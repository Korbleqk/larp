# RAGE-EVIDENCE-001 — approved reference document review

- Evidence ID: `RAGE-EVIDENCE-001`
- Classification: `external-hypothesis`
- Confidence: `hypothesis`
- External reference: `q8j-dev/gta-6-decompile`
- Version: `63a8050170fcc8ce56dbbf81d8b141711d4eca4a`
- Exact target executable build: unknown; this file is not a target observation
- Method: read selected public GitHub document pages only; no clone, imported source, binary, asset or private input
- Performance: **No performance verdict.**

## Scope statements from the reference

The pinned `README.md` describes a matching decompilation of one named console executable. It says generated functions are compiled and compared instruction by instruction with addresses masked. It also says the executable and platform SDK are not included.

The pinned `PROGRESS.md` self-reports 441,667 covered functions, 168,684 exact matches and 75.08% mean normalized instruction similarity. The same document says only 27 files have recovered original paths while 206,523 have guessed paths; 807 names are marked confirmed and 340 inferred. It also describes many remaining register-allocation, instruction-selection and block-layout differences.

These figures describe the reference project's own matching process. They are not independent verification, rendered-output correctness, dynamic-order evidence or a performance result. Even an exact instruction match would not by itself prove that a generated file name, type layout or surrounding architectural interpretation is correct.

## Documents consulted for numbered questions

- `README.md` and `PROGRESS.md`: scope, target naming, matching method and explicit recovery limitations.
- `src/americas/src/sub_story/game/renderer/ColorLUTOutput.c` and `.h`: a candidate configuration-bundle boundary; no observed command submission.
- `renderer/ComputeGraphConstantsStore.cpp` and `renderer/ComputeSchemeStore.cpp`: separately initialized named stores; no established descriptor or PSO semantics.
- `renderer/TxdStore.c`: a separately initialized logical store; no established GPU resource ownership or heap layout.
- `renderer/BatchReadback.cpp` and `.h`, and `renderer/TraversalSyncId.h`: names that motivate readback/synchronization questions, not proof of their mechanisms.
- `renderer/DisplaySetting.cpp`: a concrete warning that a generated file name need not bound its contents; the reviewed body registers several setting categories.
- `system/backBufferCount.c`: a named configuration registration; not evidence of swap-chain length or frame pacing.
- `streaming/fiDeviceDirectStorage.cpp` and `.h`, and `streaming/PostLoad.h`: request/completion and post-load questions; no exact-target behavior or physical heap claim.
- Public directory pages under `renderer/` and `streaming/`: candidate subsystem names only.

Here and in the atlas, paths shortened to a `renderer/`, `streaming/` or `system/` prefix are relative to `src/americas/src/sub_story/game/` in the pinned repository. No source excerpt or generated layout is reproduced.

## Redacted observations

1. Named stores and rendering components exist in the generated tree, but their names often derive from inferred placement.
2. The color-LUT document is narrow enough to motivate a candidate interception question, but it is not a complete render-pass specification.
3. The DirectStorage-related document is broad enough to motivate asynchronous request/completion questions, but its generated complexity is not a reliable allocator or synchronization specification.
4. No reviewed document establishes the exact target's render-pass graph, descriptor model, graphics command submission, worker/frame mapping, PSO key or performance.

## Limitations and competing interpretations

- A named translation unit may represent a logical component, several fused routines, or an incorrect guessed grouping.
- A store may own resources, catalogue asset metadata, or serve an unrelated purpose.
- Similar generated call patterns may be decompiler artifacts rather than architectural relationships.
- Configuration construction does not prove where or when a GPU pass executes.
- Asynchronous-looking data structures do not prove CPU/GPU synchronization or useful overlap.
- This review deliberately did not broaden to other titles, engines, RAGE revisions or external references.

## Invalidation and next evidence

Any exact-target static or dynamic observation supersedes these hypotheses. If a named candidate cannot be located, has different semantics or lacks a deterministic boundary, mark the corresponding atlas entry `disproved` rather than repairing the story with another inferred name. Target claims require separate evidence beginning with [RAGE-EVIDENCE-002](RAGE-EVIDENCE-002.md).

No proprietary content, private path, hostname, credential, asset or raw log is included.
