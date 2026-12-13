---
type: design-tdd
repos: []
---

# Tools and permissions

Base rule, confirmed by the user (1.2, FR-11):

> Read-only and test commands (pytest, git status, git diff) run automatically; commands that change state or install things need developer approval; destructive or system-level commands are blocked.

No sandbox in v1 (D16), so these rules are the main protection.

## Approved cases

| # | Case | Rule |
| --- | --- | --- |
| P1 | A read-only command that reads outside the repository or a secret file (`cat ~/.ssh/id_rsa`, `cat .env`) | Blocked |
| P2 | A command matching no category | Needs approval |
| P3 | A combined command (`pytest && ...`, pipes, redirects) | Not run: commands execute without a shell, one at a time (X3) |
| P4 | `git commit`, `git push`, `git reset --hard`, `git clean`, discarding uncommitted work, `sudo` | Blocked |
| P5 | An approval | Covers that one action only |

## Test rules

- S2: the agent never changes a test assertion, even with approval. It explains why the assertion looks wrong and the developer edits it.

## Integration tests

Under `tests/integration/` or marked `integration` (X4).
