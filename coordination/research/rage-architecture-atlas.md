# RAGE architecture atlas — clean-room native-PC questions

- Status: proposed for review; no entry approves implementation
- Task: `NAT-003`
- Integrated LARP base: `65f5a1ba48c498e7e6f2a9e78b84df7887af470b`
- External reference: `q8j-dev/gta-6-decompile`, commit `63a8050170fcc8ce56dbbf81d8b141711d4eca4a`
- Exact target executable build: **unknown**; no authorized target hash or target observation was supplied
- Target observations in this revision: **none**
- Performance result: **No performance verdict.**

## Purpose and evidence boundary

This atlas converts a limited public-reference review into questions that can be falsified on the exact target. It does not reconstruct RAGE or prescribe a wholesale engine rewrite. The approved reference is a matching-decompilation effort whose own documentation separates compilation and instruction similarity from semantic correctness. Most recovered source paths are explicitly described as guessed. Consequently, file names, generated types, call relationships and even instruction matches below are only `external-hypothesis` material.

No decompiled body, pseudocode, constant table, byte sequence, asset or proprietary data is reproduced here. The document review and its limitations are recorded in [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md). Every experiment is **not run** until a separate scope authorization and exact build identity exist.

Classification meanings are those in the task contract. Confidence `hypothesis` never becomes `corroborated` merely because several generated files agree. A target claim requires its own redacted evidence file. Static evidence may establish build identity or an instruction-level fact, but not dynamic order, frequency, lifetime or speed.

## Native-PC stance

Architectural fidelity is not a performance objective by itself. Fixed-console memory partitioning, submission patterns, descriptor conventions and synchronization may be necessary for compatibility in one place and counterproductive on a PC in another. Preserve observable behavior, not a console mechanism, unless target evidence shows that the mechanism itself is observable.

The first native slice follows [ADR-0001](../adr/0001-native-vertical-slices.md): one complete pass owns its uploads, descriptors, shaders, pipelines, commands and synchronization, with no compatibility translation on that pass's hot path. Other passes remain on the existing LARP path. The native path is opt-in and can fail closed to the original pass. Existing per-adapter, per-driver and per-PIX PSO blob scoping is an invariant, not a cache boundary to be relaxed.

## 1. `RAGE-RENDER-001`

- **Subsystem / question:** render graph — are named rendering components separate hardware passes, and what ordering is actually required?
- **Classification:** `external-hypothesis`
- **Description:** the reference groups color output, temporal filtering, mask creation, reflections and other image operations into separately named translation units. This suggests useful logical investigation boundaries. It does not establish a render graph, hardware-pass boundaries or their order.
- **External provenance:** pinned `README.md`, `PROGRESS.md`, and the document names under `src/americas/src/sub_story/game/renderer/`, including `ColorLUTOutput.c`, `TemporalAA.c`, `FSRCreateMasks.cpp` and `VehReflections.cpp`.
- **Target build / evidence:** target build unknown; no target claim. Reference review: [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md).
- **Confidence:** `hypothesis`
- **Unknowns:** whether the named components execute in a representative scene; whether several are fused; producers, consumers and ordering edges; whether names correspond to their contents.
- **Invalidation test:** on the exact target, record pass events and resource dependencies. Fused operations, missing invocations or a contradictory dependency sequence disproves any proposed boundary or edge.
- **Native-PC implication:** use observed pass boundaries to choose slices; do not reproduce a graph inferred from source filenames.
- **Performance relevance:** does removing translation within one observed pass reduce CPU frame time without shifting cost to GPU execution or synchronization? Unmeasured.

## 2. `RAGE-RENDER-002`

- **Subsystem / question:** pass interface — can a color-output operation be described as a bounded parameter and resource bundle?
- **Classification:** `external-hypothesis`
- **Description:** the reviewed color-LUT document appears to initialize one configuration object from caller-provided values and resolved named values. That raises the possibility of a narrow interception boundary. The document does not show command recording or prove where the operation runs.
- **External provenance:** pinned `src/americas/src/sub_story/game/renderer/ColorLUTOutput.c` and its corresponding header, at document granularity.
- **Target build / evidence:** target build unknown; no target claim. Reference review: [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md).
- **Confidence:** `hypothesis`
- **Unknowns:** parameter semantics, resource formats, pass frequency, render-target state, neighboring-pass dependencies and whether the recovered function is semantically correct.
- **Invalidation test:** if the exact target has no matching invocation, if the candidate performs multiple incompatible operations, or if its inputs/outputs cannot be captured deterministically, reject this boundary.
- **Native-PC implication:** a real parameter bundle could be converted once into pass-local native state rather than repeatedly rediscovered through compatibility structures.
- **Performance relevance:** is per-frame parameter and binding translation a measurable cost for this pass? Unmeasured.

## 3. `RAGE-RESOURCE-001`

- **Subsystem / question:** resource creation and ownership — do named stores own GPU resources or only logical asset catalogues?
- **Classification:** `external-hypothesis`
- **Description:** texture, drawable and compute-related stores are initialized as distinct named objects. This suggests separation between logical catalogues, but it does not establish ownership of a D3D12 resource, allocation lifetime, aliasing or residency.
- **External provenance:** pinned `renderer/TxdStore.c`, `streaming/DrawableStore.c`, `streaming/DwdStore.c`, `renderer/ComputeGraphConstantsStore.cpp` and `renderer/ComputeSchemeStore.cpp`, relative to the approved source root.
- **Target build / evidence:** target build unknown; no target claim. Reference review: [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md).
- **Confidence:** `hypothesis`
- **Unknowns:** ownership, creation time, upload path, destruction, sharing, eviction, resource-state transitions and whether store names are inferred correctly.
- **Invalidation test:** trace one selected input through the exact target and LARP fallback. If store identity does not map to a stable resource or if ownership is shared across other objects, reject a store-owned native design.
- **Native-PC implication:** define native ownership from observed lifetime and usage, not from a catalogue name. Keep the first slice independent of streaming redesign.
- **Performance relevance:** can direct resource handling avoid copies or mirror bookkeeping without changing residency or lifetime? Unmeasured.

## 4. `RAGE-RESOURCE-002`

- **Subsystem / question:** lifetime, aliasing and residency — which resource hazards must the first native pass preserve?
- **Classification:** `target-experiment`
- **Description:** no reviewed external document answers this for the exact target. A pre-implementation observation must enumerate each input/output, its state before and after the pass, reuse across frames and any overlapping allocation.
- **External provenance:** the store and streaming documents in `RAGE-RESOURCE-001` motivate the question only; none is evidence of aliasing or residency.
- **Target build / evidence:** exact hash unknown; experiment not run. Plan and required record: [RAGE-EVIDENCE-002](rage-atlas-evidence/RAGE-EVIDENCE-002.md).
- **Confidence:** `hypothesis`
- **Unknowns:** heap placement, suballocation, aliases, residency changes, read/write hazards, upload completion and cross-frame reuse.
- **Invalidation test:** observation of an alias or cross-frame dependency disproves a design that assumes exclusive, transient resources. Validation errors or state mismatches also invalidate the proposed model.
- **Native-PC implication:** use ordinary PC resource lifetimes and explicit barriers where semantics allow; retain conservative ownership and fallback for unresolved cases.
- **Performance relevance:** would native allocation or barrier choices reduce copies and stalls, or merely move them? Unmeasured.

## 5. `RAGE-BINDING-001`

- **Subsystem / question:** descriptors and binding — are named constants and scheme stores separable from hardware binding state?
- **Classification:** `external-hypothesis`
- **Description:** separate constant/scheme store initialization and named-value resolution in the color-LUT document suggest layers between logical parameters and GPU-visible state. They do not reveal descriptor tables, root parameters or update frequency.
- **External provenance:** pinned `renderer/ComputeGraphConstantsStore.cpp`, `renderer/ComputeSchemeStore.cpp` and `renderer/ColorLUTOutput.c`.
- **Target build / evidence:** target build unknown; no target claim. Reference review: [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md).
- **Confidence:** `hypothesis`
- **Unknowns:** binding slots, descriptor lifetime, dynamic updates, static samplers, root-signature equivalents and whether logical names are stable within one build.
- **Invalidation test:** if observed bindings change outside the proposed pass contract, or if logical values cannot be mapped unambiguously to native descriptors, reject the mapping.
- **Native-PC implication:** build a small explicit pass-local root signature and descriptor set from observed inputs; avoid consulting the translator for each draw/dispatch.
- **Performance relevance:** does pass-local descriptor reuse reduce CPU time without increasing GPU stalls or memory pressure? Unmeasured.

## 6. `RAGE-COMMAND-001`

- **Subsystem / question:** command recording and submission — where does one pass begin and end on each queue?
- **Classification:** `target-experiment`
- **Description:** the reference review does not establish graphics command recording or submission semantics. The exact target and fallback must be observed before defining a native command-list boundary.
- **External provenance:** no reviewed document supports a graphics-queue claim; `README.md` and `PROGRESS.md` limit the evidentiary value of generated source.
- **Target build / evidence:** exact hash unknown; experiment not run. Plan: [RAGE-EVIDENCE-002](rage-atlas-evidence/RAGE-EVIDENCE-002.md).
- **Confidence:** `hypothesis`
- **Unknowns:** command allocator reuse, list granularity, queue, submission batching, event order and whether CPU record order equals GPU execution order.
- **Invalidation test:** a capture showing the candidate split across submissions or interleaved with dependent work disproves a single-list assumption.
- **Native-PC implication:** record the pass directly into the observed compatible queue/list context; do not introduce a new queue or parallel recording merely because PC hardware allows it.
- **Performance relevance:** can direct recording remove translation overhead without adding submissions, barriers or waits? Unmeasured.

## 7. `RAGE-SYNC-001`

- **Subsystem / question:** synchronization — do readback and traversal names imply reusable asynchronous completion patterns?
- **Classification:** `external-hypothesis`
- **Description:** separately named readback and traversal-synchronization components raise the question of deferred completion. Their generated interfaces do not establish a fence, event, wait or frame relationship for this pass.
- **External provenance:** pinned `renderer/BatchReadback.cpp`, its header, and `renderer/TraversalSyncId.h`.
- **Target build / evidence:** target build unknown; no target claim. Reference review: [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md).
- **Confidence:** `hypothesis`
- **Unknowns:** whether the names match behavior, CPU/GPU direction, completion objects, wait sites and frame latency.
- **Invalidation test:** if exact-target capture shows no asynchronous dependency for the candidate, any readback/fence design based on these names is unnecessary. A hidden cross-frame dependency disproves a pass-local transient design.
- **Native-PC implication:** preserve only observed hazards; use the smallest compatible native synchronization scope and never add a blocking wait for convenience.
- **Performance relevance:** does existing compatibility synchronization serialize work that native synchronization could overlap safely? Unmeasured.

## 8. `RAGE-JOBS-001`

- **Subsystem / question:** jobs and frame boundaries — which threads prepare the pass and which frame consumes it?
- **Classification:** `target-experiment`
- **Description:** no reviewed document establishes worker scheduling or frame boundaries. A target experiment must correlate preparation, recording, submission and completion with anonymized thread and frame identifiers.
- **External provenance:** compute-related store names in `renderer/ComputeGraphConstantsStore.cpp` and `renderer/ComputeSchemeStore.cpp` are questions only, not evidence of a job system.
- **Target build / evidence:** exact hash unknown; experiment not run. Plan: [RAGE-EVIDENCE-002](rage-atlas-evidence/RAGE-EVIDENCE-002.md).
- **Confidence:** `hypothesis`
- **Unknowns:** producer thread, worker count, job dependencies, frame indexing, present boundary and cross-frame latency.
- **Invalidation test:** if multiple frames can own the same proposed per-frame object concurrently, a single-frame reuse design is disproved.
- **Native-PC implication:** keep the first slice on the observed execution path; do not rewrite the job system or add worker contention as part of a render-pass experiment.
- **Performance relevance:** is translation on a critical worker, and can native execution reduce that work without hurting frame pacing? Unmeasured.

## 9. `RAGE-STREAM-001`

- **Subsystem / question:** streaming — are request issue and completion separate phases?
- **Classification:** `external-hypothesis`
- **Description:** the reviewed DirectStorage-related document appears to wrap request construction, issue and completion tracking in a device abstraction. This supports asking whether readiness is asynchronous; it does not establish exact behavior or GPU heap semantics.
- **External provenance:** pinned `streaming/fiDeviceDirectStorage.cpp` and header, plus `streaming/PostLoad.h`.
- **Target build / evidence:** target build unknown; no target claim. Reference review: [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md).
- **Confidence:** `hypothesis`
- **Unknowns:** request granularity, completion signal, cancellation, destination ownership, decompression path and relation to rendering.
- **Invalidation test:** if requests on the exact target complete synchronously within the issuing call, the separate-phase hypothesis is disproved. If the selected pass consumes only already-resident inputs and has no observed streaming dependency, a streaming integration hypothesis is disproved for this slice.
- **Native-PC implication:** consume an explicit readiness contract at the pass boundary; do not block on or redesign streaming in the first pass.
- **Performance relevance:** are input-ready stalls visible during the pass, or are they unrelated to its translation cost? Unmeasured.

## 10. `RAGE-HEAP-001`

- **Subsystem / question:** heaps and allocators — are logical stores independent from physical allocation?
- **Classification:** `external-hypothesis`
- **Description:** the reference has separate store objects and streaming allocation-related activity, but the reviewed documents do not connect them to a trustworthy heap layout. No aliasing or fixed console partition should be inferred.
- **External provenance:** pinned `renderer/TxdStore.c`, `renderer/ComputeGraphConstantsStore.cpp`, `streaming/fiDeviceDirectStorage.cpp` and `PROGRESS.md` as a warning about generated layout accuracy.
- **Target build / evidence:** target build unknown; no target claim. Reference review: [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md).
- **Confidence:** `hypothesis`
- **Unknowns:** allocator identity, suballocation, alignment, heap type, residency budget, reuse safety and fragmentation behavior.
- **Invalidation test:** target observations that contradict a proposed ownership or reuse interval disprove it; decompiler-recovered structure layout alone cannot settle the question.
- **Native-PC implication:** prefer clear PC-side ownership and measured reuse. Do not clone fixed-console heaps unless an observed semantic dependency requires them.
- **Performance relevance:** could native lifetime management reduce memory traffic or hitches without causing fragmentation and residency regressions? Unmeasured.

## 11. `RAGE-PSO-001`

- **Subsystem / question:** shader/PSO identity — does a scheme store define a reusable compiled-state boundary?
- **Classification:** `external-hypothesis`
- **Description:** a distinctly named compute scheme store suggests a possible indirection for compiled schemes. It does not reveal shader bytes, state keys, PSO creation time, cache identity or correctness.
- **External provenance:** pinned `renderer/ComputeSchemeStore.cpp` and `renderer/ComputeGraphConstantsStore.cpp`.
- **Target build / evidence:** target build unknown; no target claim. Reference review: [RAGE-EVIDENCE-001](rage-atlas-evidence/RAGE-EVIDENCE-001.md).
- **Confidence:** `hypothesis`
- **Unknowns:** shader identity, permutation inputs, root signature, blend/raster/depth state, cache lifetime, driver specificity and warmup behavior.
- **Invalidation test:** if one logical scheme maps to states outside the proposed key, or if identical keys produce different required states, the key is incomplete and must not be used.
- **Native-PC implication:** derive a native PSO key from all observed shader and fixed-function state. Retain LARP's per-adapter, per-driver and per-PIX blob scoping; never share a blob on a partial identity.
- **Performance relevance:** can direct PSO reuse avoid translation and compilation hitches while preserving cold/warm cache distinctions? Unmeasured.

## 12. `RAGE-CANDIDATE-001`

- **Subsystem / question:** minimal vertical slice — is the color-LUT output operation a useful first native pass?
- **Classification:** `target-experiment`
- **Description:** propose one color-LUT output pass, and only that pass, as the candidate. The native implementation would own its input/LUT bindings, shaders, PSO, output binding, transitions, command recording and required synchronization. Selection is conditional on the exact-target preflight; no implementation is authorized by this atlas.
- **External provenance:** pinned `renderer/ColorLUTOutput.c` supplies the candidate name and parameter-bundle hypothesis only.
- **Target build / evidence:** exact hash unknown; experiment not run. Candidate, oracle and fallback plan: [RAGE-EVIDENCE-003](rage-atlas-evidence/RAGE-EVIDENCE-003.md).
- **Confidence:** `hypothesis`
- **Unknowns:** whether it executes in the chosen scene, actual entry/exit ABI, pass multiplicity, formats, dimensions, LUT origin, neighbors and cost.
- **Invalidation test:** reject the candidate if preflight cannot identify one bounded invocation and deterministic input/output, or if correctness requires porting adjacent passes, streaming or the job system.
- **Native-PC implication:** if preflight confirms the boundary, this would be one small complete pass consistent with ADR-0001, not a renderer rewrite. All other work stays on LARP fallback.
- **Performance relevance:** is this pass frequent and costly enough for native execution to matter? Reject it as a performance milestone if measurement shows negligible cost.

## 13. `RAGE-CORRECTNESS-001`

- **Subsystem / question:** correctness oracle — can native output be compared with the original LARP pass on identical inputs?
- **Classification:** `target-experiment`
- **Description:** use the existing LARP pass as the differential oracle. Debug-only readback compares the candidate's input and output against fallback for the same invocation, with dimensions, format and pass neighbors checked as well as pixel values.
- **External provenance:** no external correctness oracle is claimed; `README.md` and `PROGRESS.md` concern instruction matching, not rendered-output correctness.
- **Target build / evidence:** exact hash unknown; experiment not run. Protocol: [RAGE-EVIDENCE-003](rage-atlas-evidence/RAGE-EVIDENCE-003.md).
- **Confidence:** `hypothesis`
- **Unknowns:** determinism, numeric precision, permitted rounding, HDR range, color space and the correct comparison tolerance.
- **Invalidation test:** unexplained pixel differences, changed pass neighbors, NaN/Inf introduction, validation errors or state leakage fail the oracle. Tolerances may not be loosened after seeing candidate output.
- **Native-PC implication:** correctness evidence is produced before performance capture; readback instrumentation stays out of measured hot paths.
- **Performance relevance:** none until correctness passes. **No performance verdict.**

## 14. `RAGE-PERF-001`

- **Subsystem / question:** native benefit — does the complete native pass outperform fallback under comparable conditions?
- **Classification:** `target-experiment`
- **Description:** after correctness, compare native off/on using the integrated NAT-002 reports and comparison tool. The experiment changes only the reviewed native switch on one LARP build. Cold/warm cache state and repeated baseline variability are recorded separately.
- **External provenance:** none; performance cannot be inferred from the external reference.
- **Target build / evidence:** exact hash unknown; experiment not run. Protocol: [RAGE-EVIDENCE-004](rage-atlas-evidence/RAGE-EVIDENCE-004.md).
- **Confidence:** `hypothesis`
- **Unknowns:** CPU/GPU bottleneck, run variance, warmup, pass cost, GPU timestamp overhead and memory effects.
- **Invalidation test:** invalid/inconclusive NAT-002 evidence, confounded settings, correctness failure or overlapping run-to-run variability prevents a benefit claim. A regression is a valid negative result.
- **Native-PC implication:** expand to another pass only after reproducible benefit or a documented diagnostic reason to continue. Otherwise keep the path disabled and reconsider the slice.
- **Performance relevance:** median, p95 and p99 frame time, hitch counts and memory deltas are questions for this experiment. **No performance verdict.**

## Bounded input to a future NAT-004 contract

Kimi may write NAT-004 around `RAGE-CANDIDATE-001` only with these gates:

1. **Preflight before runtime changes:** record the exact authorized target SHA-256 and LARP commit; identify one candidate invocation; enumerate ABI, queue, pass neighbors, resources, formats, bindings and synchronization. Missing identity or an ambiguous boundary stops the task.
2. **Owned implementation:** one complete native color-LUT output pass and its interception glue. No global render graph, job-system rewrite, streaming rewrite, general shader compiler or adjacent-pass port.
3. **Fallback:** default off. Any signature mismatch, unsupported format/layout, incomplete binding, PSO validation failure, unexpected pass multiplicity or unresolved lifetime must leave the whole candidate on the original LARP path, never half native.
4. **Correctness first:** complete the differential oracle in `RAGE-EVIDENCE-003`, with pre-registered numeric criteria and no private assets or raw dumps committed.
5. **Performance second:** use `RAGE-EVIDENCE-004`. Debug readback, GPU timestamp runs and ordinary frame-time runs remain separate. No FPS claim comes from implementation or a single pair of captures.
6. **Stop conditions:** absent pass, negligible cost, unresolved correctness, unavoidable adjacent-pass dependencies or reproducible regression closes or parks the slice without expanding scope.

This is enough to bound NAT-004 without treating any generated external source as a specification.
