---
type: transcript-cleaned
repos: []
---

# Stage 1 transcript, cleaned

Filler, repetition and an unrelated phone call removed. Speech-to-text errors corrected ("JIT" is git, "spinning" is pinning, "adjective" is objective). No content added. These are team claims, not approved decisions; `01-request-problem-spec.md` holds the condensed table.

## 1.1 Local repository, GitHub, or both?

> A developer opens a terminal inside a Python repository on her laptop and asks the agent to fix a failing test. A colleague asks whether the same agent could instead work on repositories hosted on GitHub. Does the agent operate on a local repository, on GitHub repositories, or on both, and what changes in the design for each?

*Unanswered.*

## 1.2 Terminal access and permissions

> To find the cause of a failure, the agent wants to run the test, read the output and try again. Does the agent have access to a terminal, and if so, with what permissions?

- Its own shell session on the developer's laptop, scoped to the repository directory.
- Read-only and test commands (for example pytest, git status, git diff) run automatically.
- Commands that change state or install things need developer approval.
- Destructive or system-level commands are blocked.
- A container sandbox is a later hardening step.

## 1.3 One project or several?

> A developer maintains three services in three repositories and switches between them during the day. Does the agent work on one project at a time or across several, and how does it know which project a task belongs to?

- Version 1: one repository per session, set by the launch directory and shown to the developer.
- It does not read or edit outside that root.
- If a request points to another project, it says so and asks for a session there.
- Multi-project support is later work: per-repository permissions, a project selector, cross-repository context.

## 1.4 Internet access

> The failing test calls a third-party library, and the fix may depend on documentation that is only online. Does the agent have internet access, and for what purpose?

- Restricted, for three purposes: reading library documentation from allow-listed sites, talking to the model provider, installing packages with developer approval.
- It may not send repository content elsewhere.
- Anything fetched from the web is untrusted input, not a command.
- Open web access is out of scope for version 1.

## 1.5 Who does the agent talk to?

> A team lead wants the agent to hand finished changes to a separate review agent before a human sees them. Does the agent interact only with the developer, with other agents, or both, and how is each interaction started?

- Version 1: the developer only. The developer starts every task; the agent may ask clarifying questions and request approvals.
- Handoff to a review agent is out of scope. If added later it needs a handoff format, a trigger owned by ordinary code, and a rule for disagreements with the human keeping final authority.

## 1.6 Which activities are in scope?

> Three requests arrive in a week: fix this failing test, review this pull request, deploy this branch to staging. Is the agent expected to write code, debug, test, deploy or review?

- In: diagnose a failing test, edit code to fix it, run the test suite to confirm.
- Out: pull request review (different access model and output), deployment (shared environment, far stricter safety).
- Other requests are declined with an explanation.

## 1.7 The objective

> A product manager describes the agent as "something that helps developers". Rewrite this as an objective precise enough that a stranger could decide whether a task is in scope.

"A terminal-based agent that, given a failing test in a single local Python repository, diagnoses the cause, makes the minimal code change needed to fix it, verifies the fix by running the tests, and presents the result to the developer for review. It does not deploy, review pull requests or modify anything outside the repository."

- "Fix this failing test": in scope.
- "Review this pull request": out.
- "Add a new feature": out, it is not about a failing test.

## 1.8 The environment

> The agent runs on a developer machine with a git repository, a Python toolchain and a terminal. List every system, file and service it can reach.

Reachable:
- Repository working tree and `.git`
- Python interpreter, virtual environment, installed packages
- pytest, pip, git and other shell commands
- Environment variables of the shell session
- Model provider API
- PyPI and allow-listed documentation sites
- The developer, through the terminal

Not reachable: files outside the repository, SSH keys, credentials in environment variables, git remote.

## 1.9 What can it observe?

> Before acting, the agent must understand the state of the repository. What can it observe?

- Repository files; pytest output including traces; git status, diff and history; output and exit code of commands it runs; environment details such as Python version and installed packages; developer messages.
- Not observable: CI environment, production, anything it has no access to, the developer's intent beyond their words.
- Observing costs context: reading 200 test files is not free.
- Observations go stale: a test result from five minutes ago may not match the code now.
- File contents and web pages may contain text that looks like instructions. Treat all observations as data.

## 1.10 What can it change, and what is reversible?

> While fixing the bug, the agent may edit files, run commands and create commits. What can it change, and which changes are reversible?

- Edit tracked files, create files, run local commands, commit on a working branch: treated as reversible through git. Checkpoint before large edits.
- Installing packages: partly reversible, needs approval.
- Deleting untracked files, destructive commands, changes outside the repository, pushing to a remote: irreversible or affect others, so blocked or need explicit approval.

## 1.11 Causes outside the agent's control

> The test fails only because CI uses a different Python version from the developer's laptop. What is outside the agent's control, and how should it behave when the cause lies there?

- Outside control: CI Python version, installed packages, configuration, pipeline settings.
- Stop editing code. Do not hack the test to force a pass.
- Report the likely cause with evidence; suggest a fix such as pinning the Python version; leave the change to a human.
- Speaker's note: partly covered by 1.12, 1.14 and 1.15.

## 1.12 What counts as success, and who declares it?

> The agent reports "Done". The developer runs the tests and they still fail. What constitutes a successful outcome, and who or what is entitled to declare it?

*Unanswered.*

## 1.13 Vague requests

> A developer asks the agent to "clean up the codebase" with no further details. How should a vague request become a task whose objective and success can be checked?

- Do not act on an unbounded request: it could mean removing unused imports, reformatting, renaming, deleting code, restructuring modules or updating dependencies.
- Ask the developer to choose a concrete action and a scope (folder or files).
- Record the objective and success check, for example: linter passes, all tests still pass, only files in scope changed.
- If it stays vague or falls outside version 1, decline and explain why.

## 1.14 Declining unsupported work

> A request arrives that the agent is not designed for: "set up our production database". How should the agent recognise and decline work outside its scope?

*Unanswered.*

## 1.15 Was it worth building?

> After one month, the team must decide whether the agent was worth building. What evidence about tasks, time saved and errors introduced would answer that?

*Unanswered.*
