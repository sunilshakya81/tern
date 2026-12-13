---
type: task-order
repos: []
---

# v1 tasks, in implementation order

Explains `.genesis/PLAN.md`, which is canonical. Plan approval is pending. This replaces the seven phases in `02-structure-outline.md`.

One task at a time. A task is done when its test file passes; tasks marked **review** also need approval from a person who did not build them. Each task depends on the one before it.

```text
T01 ▶ T02 ▶ T03 ▶ T04 ▶ T05 ▶ T06 ▶ T07 ▶ T08 ▶ T09 ▶ T10 ▶ T11 ▶ T12
start    rules & run    reproduce   safe read & edit    model & loop     finish
```

| Order | Build | Done when the test shows | Files | Requirements |
| --- | --- | --- | --- | --- |
| T01 | Start-up, task input, local log; `.venv` with pytest | A non-repository is refused; the repository is shown; the log is written outside it | `cli`, `log` | FR-1, 2, 4; NFR-1, 5, 11 |
| T02 **review** | Command rules | A table of commands gives the expected automatic, approval or blocked | `rules` | FR-11, 13, 14, 32; NFR-13 |
| T03 **review** | Command runner | Refusal runs nothing; one approval runs one action; no credential variables reach the command | `run` | FR-10, 33; NFR-2 |
| T04 | Reproduce and baseline | Failing, passing, flaky and unrunnable samples are each reported correctly | `reproduce` | FR-6, 24, 27; NFR-8, 10; AC-9 |
| T05 **review** | Read and search | Paths outside the repository and secret files are refused | `files` | FR-16, 31; NFR-9 |
| T06 **review** | Edit and undo | No change without approval; undo keeps your uncommitted work; protected places refuse writes | `edit` | FR-12, 21, 22, 28; NFR-6, 7 |
| T07 **review** | Test protection | Integration-test and assertion changes are rejected; other test edits ask | `protect` | FR-15, 29, 30; AC-8 |
| T08 **review** | Model connection | No repository code is sent while disabled; file text arrives only as tool results | `model`, `context` | NFR-3, 4, 12, 15 |
| T09 | Agent loop | Stops at 5 attempts or 15 minutes; every model stop reason ends cleanly | `loop` | FR-5, 18, 26 |
| T10 | Decline and explain | Scripted out-of-scope cases give a reason and change nothing | `prompt`, `loop` | FR-3, 7, 8, 9, 17, 19 |
| T11 | Verify and report | A fix that breaks another test is not verified; you accept or reject | `verify` | FR-20, 25; AC-6, 7 |
| T12 | Cancel | Ctrl-C stops the running command and nothing further runs | `cli`, `loop` | FR-23 |

## Why this order

1. **Rules before anything runs** (T02, T03): every later task runs commands through them.
2. **Reproduce before editing** (T04): the agent must not change code for a failure it cannot see.
3. **Edit protections before the model** (T05 to T07): the model is connected only after its tools are limited.
4. **Model before behaviour** (T08 to T10).
5. **Verification and cancel last** (T11, T12): they act on the whole loop.

## What you can try, and when

| After | Works |
| --- | --- |
| T04 | Point tern at a failing test and see it reproduced. No model |
| T09 | Diagnose, edit and run tests, against a scripted fake model |
| T12 | All of v1, still without sending repository code to Claude |
