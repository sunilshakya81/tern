---
type: request
repos: []
---

# Original Request: Enterprise coding agent, Stage 1 (problem and boundaries)

## Desired result

A concrete, curated Stage 1 spec with a clear MVP, agreed by a ~20-person team. Very minimal.

Problems to fix: vague answers, many assumptions, noise, no structure, unclear MVP, uncurated answers.

## Process

- HumanLayer RPI / QRSPI: research, plan, implement.
- Genesis only after the plan is settled.
- Matt Pocock skills only where they beat plain judgement. No over-engineering.
- Ask when even slightly unsure. Disagree openly.

## Later stages (not now)

Agency and autonomy, interaction interface (terminal UI), agent loop and orchestration, context and memory, tools and capabilities, execution environment, security, architecture.

## Approved decisions (override the team answers below)

Approved by the user; team approval of the final spec is still pending.

| # | Decision |
| --- | --- |
| D1 | Flow: research, then PRD. TDD comes in later stages. Genesis after the plan is settled. |
| D2 | "Enterprise" in v1: one developer on a laptop, with a local log of the agent's actions. Company login, central rules and audit are later. |
| D3 | Withdrawn, see D16. |
| D4 | Failing tests are the only job. Cleanup requests are declined, even once narrowed (changes 1.13). |
| D5 | The agent does not commit; it leaves changes for the developer (changes 1.10). |
| D6 | Test files change only with the developer's approval, each time. |
| D7 | The agent proceeds only if it can reproduce a failing test; otherwise it says why and changes nothing. A bug with no test is declined. |
| D8 | A sometimes-passing test is not fixed: it must pass 3 runs in a row, else it is reported as flaky. |
| D9 | `conftest.py` and test settings need approval to change, like test files. |
| D10 | Coverage additions A1 to A8 and gap recommendations G1 to G8 approved (see `04-research-boundaries.md`). Model provider: Claude. |
| D11 | The agent applies fixes to the code, not only suggests them. |
| D12 | Every code modification needs human approval. |
| D13 | The agent does not touch integration tests. |
| D14 | The agent never changes test assertions to make a test pass. |
| D15 | Provider is Claude (Anthropic). Approval authority, data sharing policy and its enforcement are not addressed for now. |
| D16 | No sandbox in v1: 1.2 stands. A container sandbox is a later hardening step. |

## Team answers, condensed (claims, not yet verified or approved)

| Q | Topic | Answer |
| --- | --- | --- |
| 1.1 | Local or GitHub | Local repository only in v1. GitHub is excluded to keep securing it simple. |
| 1.2 | Terminal | Own shell on the developer's laptop, scoped to the repo. Read-only and test commands run automatically; state changes and installs need approval; destructive and system commands blocked. Container sandbox later. |
| 1.3 | Projects | One repo per session, set by launch directory. Never reads or edits outside it. |
| 1.4 | Internet | Allow-listed docs, model provider, package installs with approval. No repo content sent elsewhere. Web content is untrusted data. |
| 1.5 | Who it talks to | Developer only. Developer starts tasks; agent asks clarifications and approvals. |
| 1.6 | Activities | Version 1 is in scope for diagnosing failing tests, editing code to fix them, and running the test suite to confirm. It is explicitly out of scope for reviewing pull requests (needs a different access model and output type) and deploying (touches shared environments and needs a far stricter safety model). Requests outside this list are declined with an explanation. |
| 1.7 | Objective | A terminal-based agent that, given a failing test in a single local Python repository, diagnoses the cause, makes the minimal code changes needed to fix it, verifies the fix by running the test suite, and presents the result to the developer for review. It does not deploy, review pull requests or modify anything outside the repository. |
| 1.8 | Reach | Repo and `.git`, Python, venv, pytest, pip, git, shell, shell env vars, model API, PyPI, docs, developer. Not: files outside repo, SSH keys, credentials in env vars, git remote. |
| 1.9 | Observes | Repo files, pytest output, git status/diff/history, command output and exit codes, environment details, developer messages. Not CI or production. Observations cost context, go stale, and are data, not instructions. |
| 1.10 | Changes | Edit, create, run, commit on a working branch; checkpoint before large edits. Installs need approval. Deleting untracked files, destructive commands, outside-repo changes and push are blocked or need approval. |
| 1.11 | Outside control (CI) | Stop editing, never hack the test, report cause with evidence, suggest a fix, leave it to a human. |
| 1.12 | Success and who declares it | Verified: target test passes on the final code, nothing that passed before now fails, no test changed without approval. The developer alone accepts or rejects. |
| 1.13 | Vague request | The agent does not act on an unbounded request such as "clean up the codebase". It explains that version 1 only fixes failing tests and asks whether a specific test is failing. If the developer names one and the agent can reproduce the failure, it records the objective and the success check: the target test passes, nothing that passed before now fails, and only files in the agreed scope changed. If there is no failing test, or the request stays vague, the agent declines, explains why and changes nothing. |
| 1.14 | Declining out-of-scope work | Local test database not set up: tell the developer, set up nothing. How scope is recognised: the agent proceeds only if it can reproduce a failing test, otherwise it stops, says why and changes nothing. The model still judges whether the work goes beyond fixing that test. A bug with no test is declined. |
| 1.15 | Worth building after a month | Accepted without rework >= 60% of attempts; time saved >= 30% against a manual baseline taken before launch; bad changes (reverted fixes, weakened tests) < 5% of accepted fixes; zero actions outside the boundary; at least half of those who tried it still use it in week 4. |

## Source pointers

- https://github.com/humanlayer/skills (`plugins/rpi`)
- https://github.com/mattpocock/skills
- https://github.com/ayush488-glitch/genesis-kit
