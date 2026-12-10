# NAT-005 — Cross-vendor GPU identity for A/B reports

- Lane: Claude B (`agent-b`)
- State: ready only when its fork issue carries `status:ready` and `agent-b`
- Base: exact integrated commit supplied by Kimi in the fork issue at activation; the task file must exist at that commit
- Branch: `native/NAT-005-measurement-gpu-identity`
- Depends on: integrated NAT-002 comparison tooling

## Objective

Remove the NVIDIA-only limitation of `tools/measure/analyze.py` without guessing which adapter produced a capture. Reports must contain useful GPU and driver identity on single-adapter AMD and Intel Windows systems, and users of multi-adapter systems must have an explicit, documented way to identify the analyzer host adapter.

This is measurement tooling only. It does not claim that analyzer-host metadata proves which GPU rendered the title, and it does not relax NAT-002 comparability checks.

## Owned files

- `tools/measure/analyze.py`
- `tools/measure/ANALYZE.md`
- `tools/measure/tests/test_analyze.py`

Do not change the report schema, comparison tool, runtime Rust code, capture scripts, workflows, environment variables or hardware defaults. If a correct implementation requires any of those, stop and request a task revision.

## Required behavior

1. Preserve the existing working `nvidia-smi` path. GPU name and driver version are a pair from one source; never combine a name from one source with a driver from another.
2. When NVIDIA discovery is unavailable, fails or is incomplete, use a bounded, non-interactive Windows CIM/PowerShell fallback for `Win32_VideoController.Name` and `DriverVersion`. Use structured output rather than localized, delimiter-based text parsing.
3. A fallback result is accepted only when exactly one enumerated adapter has a complete, nonblank name and driver pair and there is no adapter ambiguity. Never select the first adapter, an adapter with a preferred vendor, or an adapter that merely looks active. On ambiguity or incomplete identity, return `(None, None)`.
4. Add explicit `--host-gpu NAME` and `--host-driver VERSION` overrides for a user who knows which adapter identity to record. Require both together and reject blank values. The pair overrides automatic discovery rather than being mixed with it.
5. Discovery failures, timeouts, malformed output and unsupported platforms remain nonfatal and produce missing identity, as before. Do not invoke a shell or execute values read from CIM, logs or reports.
6. Preserve redaction and the existing `larp-measure-report@1` shape. The override values pass through the same report sanitization as automatically discovered values.
7. Document that host metadata describes the PC running the analyzer, the limits of CIM on multi-adapter systems, and a complete example using both overrides. Missing or differing identity must remain the responsibility of NAT-002 comparability validation.

## Tests

Use mocks and synthetic command output only; no GPU, game or real PowerShell/CIM query is required. Cover at least:

- existing NVIDIA discovery success and failure;
- single-adapter AMD and Intel CIM success;
- PowerShell single-object versus array JSON shapes;
- multiple adapters, incomplete pairs and malformed JSON failing closed;
- CIM timeout, nonzero exit and missing executable;
- no mixing of NVIDIA and CIM fields;
- explicit override success, override precedence and partial/blank override rejection;
- redaction of override values where the existing sanitizer applies;
- no regression in existing report generation and schema tests.

Run and report:

```text
python -m unittest tools.measure.tests.test_analyze -v
python -m unittest discover -s tools/measure/tests -v
```

## Acceptance

- No adapter is guessed when identity is ambiguous.
- No schema or comparison-semantics change occurs.
- Single-adapter non-NVIDIA Windows reports can carry both GPU and driver identity.
- Multi-adapter users have an explicit, documented identity path without a new environment variable.
- Existing NVIDIA behavior and all existing measurement tests remain intact.
- No hardware-validation or performance claim is made from synthetic tests.

## Next use

After integration, NAT-002 comparisons may use the improved identity fields. Real hardware A/B captures remain a separate evidence step and must still be reviewed for actual rendering-adapter identity.
