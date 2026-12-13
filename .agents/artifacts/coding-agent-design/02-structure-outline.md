---
type: structure-outline
repos: []
---

# v1 build outline

Design: `01-tdd-loop-context-interface.md`. Requirements: `../coding-agent-stage1/05-prd-v1-failing-test-agent.md`.

Code goes in a `tern/` package with tests in `tests/`. Each phase ends with passing tests against a small sample repository. Only phase 7 calls the real model in its checks; earlier phases use a scripted fake.

The rules (phase 2) are built before the model is connected (phase 3).

| Phase | You can then | Files | Check | Requirements |
| --- | --- | --- | --- | --- |
| 1. Reproduce | Point it at a failing test; it reports reproduced, passing or flaky, and records a baseline | `cli`, `ui`, `log`, `config` | Failing, passing and flaky samples give the right outcome and log | FR-1, 2, 4, 6, 24; NFR-1, 5, 8, 11; AC-9 |
| 2. Rules and safe tools | Run `read_file`, `search`, `run_command` under the rules | `rules`, `tools` | A table of commands and paths gives auto, approve or block; test processes get no tokens | FR-10, 11, 14, 16, 31, 32; NFR-6, 7, 9, 13 |
| 3. Diagnose | Claude investigates and explains the cause, or declines; nothing is edited | `loop`, `context`, `fetch_doc` | Out-of-scope requests are declined; limits and every stop reason end cleanly | FR-3, 5, 7, 8, 9, 17, 18, 19, 26, 27; NFR-2, 3, 4, 12 |
| 4. Edit with approval | Approve a diff and have it applied; undo it | `edit` | Refusal changes nothing; assertion, `skip` and integration edits are rejected; uncommitted work survives | FR-12, 13, 15, 21, 22, 28, 29, 30, 33; AC-8 |
| 5. Verify and report | Get an outcome backed by the code's own test runs | `verify` | A fix that breaks another test is not "verified" | FR-20, 25; NFR-10; AC-6, 7 |
| 6. Cancel and recover | Press Ctrl-C or kill it, then restart safely | `loop`, `log` | Kill during an edit and during a command; nothing is rerun unasked | FR-23 |
| 7. Trial | Run it on real failing tests from your team | none | Manual baseline timed first; results recorded | AC-1 to AC-5 |
