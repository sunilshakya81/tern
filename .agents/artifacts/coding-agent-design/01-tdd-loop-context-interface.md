---
type: design-tdd
repos: []
---

# v1 design: agent loop, context and terminal interface

Requirements: `../coding-agent-stage1/05-prd-v1-failing-test-agent.md`. Permissions: `../coding-agent-tools/01-tdd-permissions.md`.

## Decisions already made

| Decision | Source | Owner |
| --- | --- | --- |
| Local Python repository; one failing test per task | FR-1, FR-27 | User |
| No sandbox in v1 | 1.2, D16 | User |
| Every code modification needs approval | FR-28 | User |
| Read-only and test commands automatic; changes and installs approved; destructive blocked | FR-11, P1 to P5 | User |
| No commits; assertions and integration tests never changed | FR-13, FR-29, FR-30 | User |
| Stop after 5 fix attempts or 15 minutes | FR-26 | User |
| Model provider is Claude | NFR-12 | User |
| Python, with our own loop on the Messages API | X1 | User |
| Default model `claude-sonnet-5-5`, set in configuration | X2 | User |
| Commands run without a shell: no pipes, redirects or chaining (replaces P3) | X3 | User |
| Integration test: under `tests/integration/` or marked `integration` | X4 | User |
| The 15 minutes exclude time waiting for the developer | X5 | User |
| No compaction: long output is cut when recorded; a full context ends the task | X6 | User |

## Shape

```text
terminal UI  ◀── events ──  loop  ── build_context(state) ──▶  Claude
     │                       │
     └──── answers ─────────▶│── classify(action, config) ──▶ tools
                             │
                             └── event log ──▶ state
```

| Boundary | Interface | Rule |
| --- | --- | --- |
| Loop → UI | `emit(event)` | The UI only renders events |
| UI → loop | `ask(request) -> answer`, `cancel()` | The only way input enters |
| Loop → context | `build_context(state) -> system, tools, messages` | The only place a request is built |
| Loop → rules | `classify(action, config) -> auto, approve, block` | The only place autonomy is decided |

## 1. Agent loop

```text
reproduce target test (3 runs) ── no failure ──▶ declined or flaky
run full suite ──▶ baseline
repeat:
    check limits
    response = model(build_context(state))
    for each tool call: classify ─▶ ask if needed ─▶ run ─▶ record
until finish or give_up
completion check ──▶ outcome
```

Tools: `read_file`, `search`, `run_command(argv)`, `edit_file`, `fetch_doc` (allow-listed hosts), `finish`, `give_up`.

- Code changes only through `edit_file`, which shows the diff and waits for approval.
- A fix attempt is one approved edit followed by the test still failing.
- Tool inputs are checked against their schema before anything runs.
- All results of one response go back in one message.

| Model stop reason | Loop does |
| --- | --- |
| `tool_use` | Runs the tools |
| `end_turn` without `finish` | Asks once for `finish` or `give_up`, then ends as not fixed |
| `max_tokens` | Runs no partial tool call; retries once, then ends |
| `refusal` | Ends and says so |
| context window exceeded | Ends and says so |

### Autonomy configuration

`~/.config/tern/config.toml`, outside the repository, read once at start.

```toml
[limits]
fix_attempts = 5
minutes = 15

[commands]
auto    = [["pytest"], ["git", "status"], ["git", "diff"], ["git", "log"]]
blocked = [["git", "commit"], ["git", "push"], ["git", "reset"], ["git", "clean"], ["sudo"], ["rm"]]
# anything else: approve

[paths]
secret      = [".env*", "*.pem", "*.key"]
integration = ["tests/integration/**"]

[network]
doc_hosts = []
```

Rules config cannot loosen, held in the same module as `classify`:
- Nothing outside the repository or in `secret` is read; `.git` is never written.
- Command arguments are checked too, so `git diff --output=...` or a path outside the repository is not automatic.
- Edits that change or remove an existing `assert` or `pytest.raises`, or add `skip` or `xfail`, are rejected.
- Integration tests are never edited.

## 2. Context

`build_context` is a pure function of the state.

| Part | Content | Changes |
| --- | --- | --- |
| System | Role, scope, outcome rules | Never within a task |
| Tools | The list above | Never within a task |
| First message | Task, repository path, Python version, baseline summary | Once |
| Later messages | Model responses and tool results, in order | Append only |

- Append only, with responses stored whole: this keeps prompt caching and thinking blocks valid.
- Files are read on demand, never preloaded.
- Long output is cut to its start and end, with a note, before it is recorded.

## 3. Terminal interface

A plain line-based program, no full-screen UI in v1.

| Event | Shows |
| --- | --- |
| `task_started` | Repository and target test |
| `model_text` | Streamed text |
| `tool_started`, `tool_finished` | Command and exit code |
| `approval_requested` | Exact diff or command, `y` or `n`, default no |
| `limit_status` | Attempts and time used |
| `task_finished` | Outcome, diff, commands and results |

Control characters are stripped from file and command text before display, so output cannot fake an approval prompt.

## Failure paths

### Stop conditions

Success, give up, 5 attempts, 15 minutes, cancel, refusal, full context, or an API error left after the SDK's own retries. Every one ends in a `task_finished` event.

### Cancellation

- First Ctrl-C: stop the model stream or kill the command's process group, discard partial output, answer every pending tool call with "cancelled", report.
- Second Ctrl-C: exit. The log allows recovery.
- A refused approval returns "denied" to the model; nothing runs.

### Crash recovery

Each action is logged before it runs and again after. On restart:

| Found | Action |
| --- | --- |
| Result logged | Keep it |
| Edit started, no result | Compare the file hash with before and after; if neither, ask |
| Command started, no result | Report "outcome unknown"; never rerun without asking |
| Pending approval | Ask again |

Before each edit the original file is saved outside the repository, so only the agent's edits can be undone and uncommitted work is safe.

### File content is data, not instructions

- File text, command output and fetched pages enter only as tool results, never the system prompt.
- A prompt alone cannot enforce this. `classify` does: a persuaded model still cannot skip approval or run a blocked command.
- Test processes get a filtered environment without the Claude key or other tokens.

### Limit of all of the above

Without a sandbox, code run by tests has the developer's access: it can read files, use the network, and alter the config or log. The rules bind the agent's tool calls only.

## Appendix: minimum from later stages

| Stage | v1 includes | Left out |
| --- | --- | --- |
| 10, durable event log | One append-only JSON Lines file per task outside the repository, flushed per event, with a format version. State is rebuilt from it | Database, sync, retention policy |
| 11, completion check | Code, not the model: target test passes 3 of 3; nothing that passed in the baseline fails; diff respects the test rules; every changed file was approved. Failure returns to the loop | A second model as reviewer |
| 12, basic logging | The same log records outcome, duration, attempts, approvals, declines and token use, enough for AC-1 to AC-5. Local only; it may contain source code | Dashboards, central collection |
