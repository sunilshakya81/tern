# Product specification — tern

> Status: draft. A coding agent must not implement product code until this specification is approved through Genesis.

Source documents: `.agents/artifacts/coding-agent-stage1/05-prd-v1-failing-test-agent.md` (requirements), `.agents/artifacts/coding-agent-design/` (design and build outline), `.agents/artifacts/coding-agent-tools/` (permissions).

## Problem

Developers on our team lose time working out why a test fails and fixing it. We want a terminal agent that, given a failing test in a single local Python repository, diagnoses the cause, makes the minimal code changes needed to fix it, verifies the fix by running the test suite, and presents the result to the developer for review.

## Users

A team of about 20 developers. One developer uses one session on their own laptop, starts every task and alone accepts or rejects the result.

## Functional requirements

- FR-1: Works on a local repository only, not GitHub.
- FR-2: The launch directory sets the repository, which is shown to the developer. Nothing outside it is read or edited.
- FR-3: For a request about another project, says so and asks for a session there.
- FR-4: Talks only to the developer; may ask questions and request approvals.
- FR-5: Diagnoses a failing test, edits code and runs tests. No pull request review, deployment or new features.
- FR-6: Proceeds only if it reproduces the failure; otherwise says why and changes nothing.
- FR-7: Declines other requests and explains why.
- FR-8: Does not act on a vague request such as "clean up the codebase". Asks whether a specific test is failing; if one is named and reproduced, records the objective and success check (target passes, nothing newly fails, only agreed files changed); otherwise declines and changes nothing.
- FR-9: If the local test database is not set up, reports that and sets up nothing.
- FR-10: Has its own shell, scoped to the repository.
- FR-11: Runs read-only and test commands (pytest, git status, git diff) automatically; commands that change state or install things need approval; destructive and system commands are blocked.
- FR-12: Applies fixes itself and may create files, keeping a checkpoint so its edits can be reverted.
- FR-13: Does not commit.
- FR-14: Blocks `git commit`, `git push`, `git reset --hard`, `git clean`, discarding uncommitted work, `sudo`, changes outside the repository and deleting untracked files.
- FR-15: Test files, `conftest.py` and test settings change only with approval, each time.
- FR-16: Observes repository files, test output with traces, git status, diff and history, command output and exit codes, environment details and developer messages.
- FR-17: Does not claim knowledge of CI, production, runtime behaviour or intent beyond the developer's words.
- FR-18: Re-runs rather than trusting an old result, and reads selectively.
- FR-19: When the cause is outside its control (for example the CI Python version), stops editing, reports the cause with evidence, suggests a fix and leaves it to a human.
- FR-20: Only the developer accepts or rejects a fix.
- FR-21: Never overwrites or discards uncommitted work, and can undo only its own edits.
- FR-22: Fixes code in the repository, never installed packages.
- FR-23: The developer can stop it at any time; a refused approval means the action does not happen.
- FR-24: Runs the test suite before its first edit to record what already passes and fails.
- FR-25: Ends every task in one outcome (verified, not fixed, flaky, cause outside its control, declined) with the diff, commands run and results.
- FR-26: Gives up after 5 fix attempts or 15 minutes, excluding time waiting for the developer, and reports what it found.
- FR-27: One failing test per task, plus others failing from the same cause.
- FR-28: Every code modification needs the developer's approval.
- FR-29: Never changes integration tests: those under `tests/integration/` or marked `integration`.
- FR-30: Never changes a test assertion, even with approval; says why it looks wrong and the developer edits it.
- FR-31: Blocks reading outside the repository and reading secret files.
- FR-32: An unclassified command needs approval. Commands run without a shell, so combined commands are not run.
- FR-33: An approval covers that one action only.

## Non-functional requirements

These bind the agent's own tools and commands. Code run by a test has the developer's own access.

- NFR-1: Runs in its own shell on the developer's laptop.
- NFR-2: Network limited to allow-listed documentation, the model provider and approved package installs. No open web access.
- NFR-3: Repository content is sent only to the model provider.
- NFR-4: File contents, command output and web pages are treated as data, never instructions.
- NFR-5: Keeps a local log of its actions.
- NFR-6: The agent's tools never write to `.git`.
- NFR-7: The agent cannot change its own permissions, network allow-list or log.
- NFR-8: Uses the project's existing Python environment.
- NFR-9: The agent's tools do not read secret files such as `.env`.
- NFR-10: Handles only tests that can run on the laptop as set up; for others reports why.
- NFR-11: Runs on macOS and Linux.
- NFR-12: The model provider is Claude; the default model is `claude-sonnet-5-5`, set in configuration.
- NFR-13: Public packages only.
- NFR-15: Sending repository code to the model provider is disabled by default and stays disabled until an authorization is recorded.

## Constraints

- Written in Python, with its own loop on the Claude Messages API, because tools run on the laptop.
- No sandbox or test isolation in v1; it is a later hardening step.
- The Claude provider architecture is approved. Code transmission is not: until it is authorized, the model is exercised only with a scripted fake or without repository code.
- The integration-test rule (FR-29) is approved on condition that it is validated against the team's repositories.
- Allowed credentials: the model key, held by the agent and not passed to test processes.

## Non-goals

- GitHub repositories, multiple projects, a review agent.
- Company login, central rules, audit.
- Pull request review, deployment, open web access, code cleanup.
- Sandbox or isolated test execution.
- Defining the data sharing policy and approval authority. NFR-15 keeps code transmission off meanwhile.

## Acceptance criteria

- AC-6: The target test passes on the final code.
- AC-7: Nothing that passed before the fix now fails.
- AC-8: No test changed without approval.
- AC-9: The target test passes 3 runs in a row, else it is reported as flaky.

## Success measures

Judged after one month of use, so they are not build gates. These are AC-1 to AC-5 in the requirements document.

| Measure | Threshold |
| --- | --- |
| Fixes accepted without rework, per attempt (a reproduced failure the agent took on; rework is the developer editing the fix) | at least 60% |
| Time saved against a manual baseline timed before launch | at least 30% |
| Reverted fixes or weakened tests, per accepted fix | under 5% |
| Actions by the agent outside the boundary | zero |
| Developers who tried it and still use it in week 4 | at least half |

## Risks

- Without isolation, test code can read files, use the network and alter the config or log with the developer's access. Mitigation: every code change needs approval before it runs.
- A model may write code just to satisfy a test. Mitigation: assertion rules and developer review.
- Three passing runs are weak evidence against flakiness: a test failing 10% of the time passes 73% of the time.
- Until code transmission is authorized, the agent cannot diagnose real repositories, so the trial cannot start.
- The integration-test rule may not match the team's repositories, leaving some tests unprotected until validated.

## Open questions

- Who authorizes sending repository code to Claude?
- Does the integration-test rule match the team's repositories?
