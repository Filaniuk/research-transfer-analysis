---
description: Run a GitHub CLI operation. Use for PR management, issue tracking, workflow runs, and repo operations. Prefer gh CLI over the GitHub MCP server.
argument-hint: <action> [args]
disable-model-invocation: true
---

GitHub CLI skill — use the `gh` CLI for all GitHub operations.

Usage: /gh <action> [args]

## Common actions

**PRs**

- `/gh pr list` — list open PRs
- `/gh pr view <number>` — view a PR (description, status, checks)
- `/gh pr create` — create a PR (use pull_request_template.md if present)
- `/gh pr merge <number>` — merge a PR
- `/gh pr review <number>` — review a PR
- `/gh pr checks <number>` — show CI status for a PR

**Issues**

- `/gh issue list` — list open issues
- `/gh issue view <number>` — view an issue
- `/gh issue create` — create an issue
- `/gh issue close <number>` — close an issue
- `/gh issue comment <number> -b "<text>"` — add a comment

**Repo / misc**

- `/gh run list` — list recent workflow runs
- `/gh run view <id>` — view a workflow run and its logs
- `/gh repo view` — view repo info

## Instructions

Run: `gh $ARGUMENTS`

If $ARGUMENTS is empty or ambiguous, ask the user what GitHub action they want to perform.

Always prefer the `gh` CLI. Fall back to the GitHub MCP server only if the CLI is unavailable or
the operation cannot be expressed as a CLI command.

For PR creation, read pull_request_template.md if it exists and use it to structure the body.

Display output concisely — for long output (e.g. logs), summarize and highlight errors/warnings.
