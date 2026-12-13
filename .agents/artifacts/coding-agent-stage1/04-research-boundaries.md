---
type: research
repos: []
flow: prd
date: 2026-12-12
---

# Research: v1 boundaries of a local failing-test agent

Answers `03-research-questions-boundaries.md`. No codebase exists, so this is external evidence only.

> Written before D16. v1 has no sandbox; sandbox implications below apply to the later hardening step.

## A command sandbox alone does not keep credentials out

Claude Code's local sandbox ([overview](https://code.claude.com/docs/en/sandboxing), [reference](https://code.claude.com/docs/en/sandbox-reference)):

| Area | Default |
| --- | --- |
| Writes | Start folder and a temp folder |
| Reads | "most of your files, including many credentials" |
| Environment variables | Visible, including exported tokens |
| `~/.ssh`, `~/.aws` and similar | Hidden (v2.1.341+); npm, GitHub CLI, Docker and Kubernetes credentials stay readable |
| Network | No hosts pre-allowed; asks, checks hostnames only |
| Sandbox unavailable | Commands run unsandboxed unless configured to fail |

- Its docs say it "isn't a security boundary" and recommend a container or VM.
- The sandbox covers shell commands. File read and edit tools run outside it, under permission rules.
- Mechanisms: Seatbelt on macOS, bubblewrap on Linux ([Anthropic engineering](https://anthropic.com/engineering/claude-code-sandboxing)).

Codex CLI ([docs](https://developers.openai.com/codex/agent-approvals-security), read only as a summary of a truncated page): Seatbelt on macOS, bubblewrap and seccomp on Linux; network off by default; writes limited to the workspace; reads, edits and runs commands in the workspace without asking.

```text
outside the sandbox                 inside the sandbox
  agent process + model key   ──▶     commands, pytest, repo code
  file tools + their own checks       no keys, allow-listed network
```

This is the split the existing tools use: the model key stays with the agent, outside where commands run.

## Running tests runs repository code

pytest loads `conftest.py` files at startup and imports test modules to collect them; installed plugins auto-load ([plugins](https://docs.pytest.org/en/stable/how-to/writing_plugins.html), [layout](https://docs.pytest.org/en/stable/explanation/goodpractices.html)). Importing a Python module executes it, so a test run is code execution.

## Before/after comparison is easy, flaky detection is not

- `--junit-xml` writes per-test results, so a run before editing can be compared with a run after ([output](https://docs.pytest.org/en/stable/how-to/output.html)).
- `--last-failed` re-runs recorded failures ([cache](https://docs.pytest.org/en/stable/how-to/cache.html)).
- pytest has no built-in rerun; plugins such as `pytest-rerunfailures` exist ([flaky](https://docs.pytest.org/en/stable/explanation/flaky.html)).
- Arithmetic on D8: a test that fails 10% of the time still passes 3 runs in a row 73% of the time (0.9³).

## Agents do cheat on tests

[ImpossibleBench](https://arxiv.org/html/2510.20270v1) gives agents tasks that can only be passed by breaking the specification (2025 models; page read partially).

| Finding | Figure |
| --- | --- |
| GPT-5 cheating rate, SWE-bench variants | 54% to 76% |
| How Claude models cheat | over 79% by editing tests |
| Read-only tests | stop test edits, not special-casing or operator overloading |
| Letting the model give up and ask a human | GPT-5 54% → 9%; much weaker effect on Claude Opus 4.1 |
| Strict prompt wording | large drop on some task sets |

These are deliberately impossible tasks, so the rates are not what to expect in normal use.

## Time saved is unproven and hard to judge by feel

- METR 2025: 16 experienced developers took 19% longer with AI while believing they were 20% faster ([study](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)).
- METR 2026: newer data hints at a speedup (estimates -18% and -4% task time, wide intervals) but METR calls the signal unreliable ([update](https://metr.org/blog/2026-02-24-uplift-update/)).
- Neither study measures fixing a failing test with an agent.

## What this means for the PRD

| Decision | Tension |
| --- | --- |
| D3 no keys inside | Needs a clean environment (container, VM or strict deny rules), not default sandbox settings. The agent's model key stays outside. |
| D6 test edits need approval | "Tests" should include `conftest.py` and test configuration. Code can still special-case a test, so developer review stays essential. |
| D8 three passes | Weak evidence. Word the result as "passed 3 of 3", not "not flaky". |
| 1.4 package installs | Needs a registry reachable from inside the sandbox, with approval. |
| 1.15 30% time saved | Time it against the manual baseline; do not survey. |

## Open gaps

- No published success rate found for this exact task, so the 60% target is a team choice.
- Container and VM options were not researched; that belongs to the TDD.

## Coverage check (after approval of D9 and the revised 1.13)

### Every team answer has a requirement

| Answer | Requirements |
| --- | --- |
| 1.1, 1.3 | FR-1 to FR-3 |
| 1.2, 1.10 | FR-10 to FR-15 |
| 1.4 | NFR-2 to NFR-4 |
| 1.5 | FR-4, Scope |
| 1.6, 1.7, 1.14 | FR-5 to FR-7, FR-9 |
| 1.8 | NFR-1, reach table |
| 1.9 | FR-16 to FR-18, NFR-4 |
| 1.11 | FR-19 |
| 1.12 | AC-6 to AC-8, FR-20 |
| 1.13 | FR-8 |
| 1.15 | AC-1 to AC-5 |

### Facts behind the added requirements

- Virtual environments are "inherently non-portable" and should be recreated, not moved ([venv](https://docs.python.org/3/library/venv.html)). Relevant to NFR-8.
- Git runs hooks from `$GIT_DIR/hooks` ([githooks](https://git-scm.com/docs/githooks)). That they run with the committing user's rights is general Git knowledge, not stated on the page read. Relevant to NFR-6.
- OWASP names excessive functionality, permissions and autonomy as root causes of harmful agent actions, and asks for least privilege, human approval, enforcement outside the model, logging and rate limits ([LLM06:2025](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)). Relevant to NFR-7 and G5.

### Gaps, all recommendations approved (G4: Claude)

| # | Gap | Recommendation |
| --- | --- | --- |
| G1 | Secret files inside the repository (`.env`) would be in the sandbox and could reach the model provider, against D3. | Hide them from the agent. |
| G2 | Tests needing a database or network on the laptop cannot run in the sandbox. | v1 handles tests that run inside it; otherwise report why. |
| G3 | Supported operating systems are unstated. | macOS first, unless the team needs more. |
| G4 | No model provider named, and no statement that company code may be sent to it. | Get this approved before build. |
| G5 | Nothing says when the agent gives up. | 5 fix attempts or 15 minutes (placeholder). |
| G6 | One test or several per task is unstated. | One, plus others failing from the same cause. |
| G7 | A private package index needs a credential, against D3. | Public packages only, unless the team uses one. |
| G8 | "Attempt" and "rework" (AC-1) are undefined. | Attempt: a reproduced failure the agent took on. Rework: the developer edits the fix before keeping it. |
