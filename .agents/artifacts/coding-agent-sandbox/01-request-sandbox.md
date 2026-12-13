---
type: request
repos: []
---

> **Parked (D16):** there is no sandbox in v1. Kept for the later hardening step.

# Original Request: sandbox and execution environment for v1

Research, then technical design (TDD), for where the agent's commands and tests run.
Inputs: `../coding-agent-stage1/05-prd-v1-failing-test-agent.md` (approved by the user; team approval pending).

Requirements that constrain it: FR-2, FR-10, FR-11, FR-21, NFR-1, NFR-2, NFR-6, NFR-7, NFR-8, NFR-9, NFR-10, NFR-11, NFR-13.

Added by the user: D11 to D15 (FR-28 to FR-30). Edits need approval, integration tests are never changed, assertions are never changed to force a pass.
