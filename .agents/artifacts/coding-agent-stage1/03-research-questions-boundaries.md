---
type: research-questions
repos: []
flow: prd
---

# Research Questions: v1 boundaries of a local failing-test agent

## Key Context Pointers

No codebase exists yet, so these look at existing tools and published evidence.

## Questions

1. How do existing terminal coding agents (Claude Code, Codex CLI, others) enforce file, network and command limits, and what do they run without approval?
2. What sandbox mechanisms work for a local Python repository on macOS and Linux, and where do the model API key and package installs sit relative to the sandbox?
3. What repository code does pytest execute when it collects and runs tests?
4. What does pytest provide for comparing results before and after a change, and for repeated runs of a flaky test?
5. What published evidence exists on agents weakening tests, on success rates for fixing failing tests, and on time saved by developers using coding agents?
