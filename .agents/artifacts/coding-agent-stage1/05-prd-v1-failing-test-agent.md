---
type: design-prd
repos: []
---

# v1: a local agent that fixes failing tests

> `SPEC.md` is now authoritative. It keeps "no sandbox in v1" and disables code transmission until authorized (NFR-15).

Tags show the source: `1.x` is a team answer, `D` a later decision, † marks where the two differ (see the last section). `A` and `G` are requirements from the coverage check, approved.

## Problem to Solve

Developers on our team lose time working out why a test fails and fixing it. We want an agent that does this on the developer's laptop, proves the fix by running the tests, and leaves the developer to accept or reject it.

## Success

Judged after one month of use (1.15):

| ID | Measure | Threshold |
| --- | --- | --- |
| AC-1 | Fixes accepted without rework | at least 60% of attempts |
| AC-2 | Time saved against a manual baseline timed before launch | at least 30% |
| AC-3 | Reverted fixes or weakened tests | under 5% of accepted fixes |
| AC-4 | Actions outside the boundary | zero |
| AC-5 | Developers who tried it and still use it in week 4 | at least half |

For AC-1 (G8): an **attempt** is a reproduced failure the agent took on; **rework** is the developer editing the fix before keeping it.

## Proposed Solution

The objective (1.7, team wording):

> A terminal-based agent that, given a failing test in a single local Python repository, diagnoses the cause, makes the minimal code changes needed to fix it, verifies the fix by running the test suite, and presents the result to the developer for review. It does not deploy, review pull requests or modify anything outside the repository.

```text
request ─▶ reproduce the failure ─▶ diagnose ─▶ edit ─▶ verify ─▶ developer accepts or rejects
                    │
                    └─ cannot reproduce: say why, change nothing
```

## Solution Details

### One developer, one local repository per session

- FR-1: Works on a local repository only, not GitHub (1.1).
- FR-2: The launch directory sets the repository, which is shown to the developer. Nothing outside it is read or edited (1.3).
- FR-3: For a request about another project, it says so and asks for a session there (1.3).
- FR-4: Talks only to the developer. The developer starts every task; the agent may ask questions and request approvals (1.5).

### Only failing tests are in scope

Scope (1.6, team wording):

> Version 1 is in scope for diagnosing failing tests, editing code to fix them, and running the test suite to confirm. It is explicitly out of scope for reviewing pull requests (needs a different access model and output type) and deploying (touches shared environments and needs a far stricter safety model). Requests outside this list are declined with an explanation.

- FR-5: Diagnoses a failing test, edits code and runs tests. No pull request review, deployment or new features (1.6, 1.7).
- FR-6: Proceeds only if it reproduces the failure; otherwise it says why and changes nothing (D7).
- FR-7: Declines other requests and explains why (1.6, 1.14).
- FR-8 (1.13, team wording):

  > The agent does not act on an unbounded request such as "clean up the codebase". It explains that version 1 only fixes failing tests and asks whether a specific test is failing. If the developer names one and the agent can reproduce the failure, it records the objective and the success check: the target test passes, nothing that passed before now fails, and only files in the agreed scope changed. If there is no failing test, or the request stays vague, the agent declines, explains why and changes nothing.

- FR-9: If the local test database is not set up, it reports that and sets up nothing (1.14).

### The developer can see what it will run and change

- FR-10: It has its own shell, scoped to the repository (1.2).
- FR-11: Read-only and test commands (pytest, git status, git diff) run automatically. Commands that change state or install things need approval. Destructive and system commands are blocked (1.2).
- FR-12: It applies fixes itself, not only suggests them, and may create files and run local commands, with a checkpoint before large edits (1.10, D11).
- FR-28 (D12): Every code modification needs the developer's approval.
- FR-29 (D13, X4): It never changes integration tests: those under `tests/integration/` or marked `integration`.
- FR-30 (D14, S2): It never changes a test assertion, even with approval. If one looks wrong, it says why and the developer edits it.
- FR-13: It does not commit; the developer does (D5†).
- FR-14 (1.10, P4): `git commit`, `git push`, `git reset --hard`, `git clean`, discarding uncommitted work and `sudo` are blocked, as are changes outside the repository and deleting untracked files.
- FR-31 (P1): Reading outside the repository or reading secret files is blocked.
- FR-32 (P2, X3): An unclassified command needs approval. Commands run without a shell, so combined commands are not run.
- FR-33 (P5): An approval covers that one action only.
- FR-15: Test files, `conftest.py` and test settings change only with approval, each time (1.12, D6, D9).
- FR-21 (A1): It never overwrites or discards the developer's uncommitted work, and can undo only its own edits.
- FR-22 (A5): It fixes code in the repository, never installed packages.
- FR-23 (A7): The developer can stop it at any time. A refused approval means the action does not happen.

### It runs on the developer's laptop, limited by rules and approvals

There is no sandbox in v1 (1.2, D16). The rules below govern the agent's own tools and commands. Code that runs during a test has the developer's own access.

- NFR-1 (1.2): The agent runs in its own shell on the developer's laptop. A container sandbox is a later hardening step.
- NFR-2: Network is limited to allow-listed documentation, the model provider and package installs with approval. No open web access (1.4).
- NFR-3: Repository content is sent nowhere else (1.4). It does go to the model provider.
- NFR-4: File contents, command output and web pages are data, never instructions (1.4, 1.9).
- NFR-9 (G1): The agent's tools do not read secret files such as `.env`.
- NFR-10 (G2): Only tests that can run on the laptop as it is set up are handled; for others it reports why.
- NFR-11 (G3): Runs on macOS and Linux.
- NFR-12 (G4, X2): The model provider is Claude; the default model is `claude-sonnet-5-5`.
- NFR-13 (G7): Public packages only.
- NFR-5: Keeps a local log of its actions (D2).
- NFR-6 (A3): The agent's tools never write to `.git`.
- NFR-7 (A4): It cannot change its own permissions, network allow-list or log.
- NFR-8 (1.8): It uses the project's existing Python environment on the laptop.

Reach (1.8):

| Reachable | Not allowed by rule |
| --- | --- |
| Repository and `.git` | Files outside the repository |
| Python, virtual environment, packages | SSH keys |
| pytest, pip, git, shell | Credentials in environment variables |
| Environment variables of the shell session | Git remote |
| Model provider, PyPI, allow-listed docs | |
| The developer, through the terminal | |

### It knows what it cannot see

- FR-16: Observes repository files, test output with traces, git status, diff and history, command output and exit codes, environment details and developer messages (1.9).
- FR-17: Does not claim knowledge of CI, production, runtime behaviour or intent beyond the developer's words (1.9).
- FR-18: Re-runs rather than trusting an old result, and reads selectively because every observation costs context (1.9).
- FR-19: When the cause is outside its control, such as a different Python version in CI, it stops editing, reports the cause with evidence, suggests a fix such as pinning the version and leaves it to a human. It never alters a test to force a pass (1.11).

### "Verified" is checked by code; "done" is the developer's call

- FR-24 (A2): It runs the test suite before its first edit, to record what already passes and fails.
- FR-25 (A8): Every task ends in one stated outcome (verified, not fixed, flaky, cause outside its control, declined) with the diff, the commands run and their results.
- FR-26 (G5): It gives up after 5 fix attempts or 15 minutes, whichever comes first, and reports what it found.
- FR-27 (G6): One failing test per task, plus others failing from the same cause.
- AC-6: The target test passes on the final code (1.12).
- AC-7: Nothing that passed before now fails (1.12).
- AC-8: No test changed without approval (1.12).
- AC-9: The target test passes 3 runs in a row, else it is reported as flaky (D8).
- FR-20: The developer alone accepts or rejects (1.12).

## Scope

Later, not v1:
- GitHub repositories (1.1)
- Multiple projects: per-repository permissions, a project selector, cross-repository context (1.3)
- A review agent: handoff format, a trigger owned by ordinary code, disagreement rules, the human keeping final authority (1.5)
- Company login, central rules, audit (D2)
- Open web access, pull request review, deployment (1.4, 1.6)
- A container sandbox (1.2)

## Deferred to TDD

- How commands are classed as automatic, needing approval or blocked.
- How checkpoints work without commits.

## Not addressed in v1 (D15)

Approval authority for sending code to Claude, a data sharing policy and its technical enforcement.

## Where the original answers and later decisions differ †

| Topic | Original answer | Used above |
| --- | --- | --- |
| Sandbox (1.2, 1.8) | Developer's laptop shell, container later | **Original restored** (D16) |
| Cleanup (1.13) | A narrowed request such as "remove unused imports" is done | Declined; team wording revised and approved (D4) |
| Commits (1.10) | May commit on a working branch | No commits (D5) |
