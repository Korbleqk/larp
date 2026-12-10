# Claude Code operating rules

This repository is a native-PC performance fork. Kimi acts as technical lead and integrator; Claude Code instances are implementation agents.

## Before writing code

1. Read `AGENTS.md`, `coordination/README.md`, your assigned `coordination/tasks/NAT-xxx.md`, and its linked fork issue.
2. Confirm that the issue is assigned to your lane (`agent-a` or `agent-b`) and that its status is `ready`.
3. Start from the exact base commit in the task. Use the requested branch name.
4. Inspect the current code and existing tests. Do not assume that a referenced experiment applies cleanly.
5. If the task conflicts with current code, another PR, or a required interface, stop and report the conflict instead of improvising.

## Scope

- Modify only files allowed by the task. Shared interfaces belong to Kimi, not to either implementation lane.
- Do not add features, flags, dependencies, refactors, formatting churn, or follow-up work that was not requested.
- Do not commit game files, proprietary binaries, dumps, caches, logs containing private paths, credentials, or tokens.
- Preserve the original execution path and keep experimental native behavior disabled by default.
- Never claim a performance improvement without before/after evidence collected under the required protocol.

## Implementation and verification

- Make focused commits. Review every changed line before opening a pull request.
- Add the required regression tests. Run the task's checks locally when the environment permits.
- Distinguish tests actually run from tests deferred to CI or hardware validation.
- Do not mark hardware testing complete from unit tests alone.
- Do not merge, approve your own work, alter branch protection, or edit another lane's task.

## Pull request

Open one pull request using `.github/PULL_REQUEST_TEMPLATE/native_task.md`, linking the fork issue and exact task ID. Include:

- the implementation summary and any deviation requested during review;
- the complete diff stat and new hot-path work;
- exact commands and results for every check actually run;
- before/after evidence when required;
- remaining risks and the next decision Kimi must make.

Kimi reviews the diff, requests corrections, merges accepted work, and updates subsequent tasks. A summary from an implementation agent is evidence to inspect, not proof of correctness.
