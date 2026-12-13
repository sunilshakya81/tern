---
type: research
repos: []
flow: tdd
date: 2026-12-12
---

> **Parked (D16):** there is no sandbox in v1. Kept for the later hardening step.

# Research: sandboxing a local Python repository on macOS

Answers `02-research-questions-sandbox.md`. This Mac: macOS 27.2.1, Apple silicon, Docker CLI installed (daemon not running), `sandbox-exec` present, none of the other tools installed. **Nothing below was tried; it is all from documentation.**

## Two VM options are free for commercial use

| Option | Isolation | Network allow-list | Protect part of a writable folder | Cost and licence |
| --- | --- | --- | --- | --- |
| Docker Sandboxes (`sbx`) | microVM per sandbox | Built in, deny by default | Not documented | CLI free, also commercial; needs Docker sign-in |
| Apple `container` | VM per container | Not documented (host-only network exists) | Not documented | Apache-2.0 |
| Anthropic `sandbox-runtime` | macOS process rules, no VM | Built in, deny by default | Yes (`denyRead`, `denyWrite`) | Apache-2.0, beta |
| Docker Desktop containers | containers in a shared VM | not researched | not researched | Paid above 250 employees or $10M revenue |
| Colima | VM running Docker or containerd | not stated | not stated | MIT |

Sources: [sbx overview](https://docs.docker.com/ai/sandboxes/), [sbx defaults](https://docs.docker.com/ai/sandboxes/security/defaults/), [sbx network rules](https://docs.docker.com/ai/governance/local/network-rules/), [apple/container](https://github.com/apple/container), [sandbox-runtime](https://github.com/anthropics/sandbox-runtime), [Desktop licence](https://docs.docker.com/subscription/desktop-license/), [Colima](https://github.com/abiosoft/colima).

## Sharing the real repository exposes it

- `sbx` direct mode: the agent can "read, write, and delete any file", including hidden files and git hooks.
- `sbx` clone mode (`--clone`): the repository is mounted read-only and work happens in a private clone. `.env` stays readable. Not available from a secondary git worktree. Whether uncommitted changes reach the clone was not checked.
- Apple `container`: a mount is read-only or read-write as a whole. Its experimental path masking is not documented for shared host folders.

```text
direct mount     real repo ◀──read/write──▶ sandbox
copy             real repo ──filtered copy──▶ sandbox ──diff──▶ approval ──▶ real repo
```

A copy is a design idea, not a documented feature of these tools. It would leave secret files out, keep `.git` hooks and uncommitted work safe, and put the test rules (FR-29, FR-30) in ordinary code where the diff is applied.

## The process-level option is weaker for these requirements

- It reads everywhere by default, so NFR-1 depends on deny rules being complete.
- It uses `sandbox-exec`, which a [mirrored man page](https://keith.github.io/xcode-man-pages/sandbox-exec.1.html) marks DEPRECATED (not checked against an Apple-hosted page).
- Commands run on macOS itself, so it does not by itself give a separate Python environment (NFR-8).

## Environment and speed

- A VM runs Linux: the laptop's virtual environment cannot be reused, and tests that need macOS will not run.
- `sbx` shares the folder directly, without a sync step. Apple says named volumes are faster than shared folders. Neither gives numbers.

## Open gaps

- Startup time, test speed and the copy approach are untested.
- Restricting Apple `container` to named hosts would need a proxy we build.
- Which integration tests the team has, and whether they need services or a network, is unknown.
