# Agent KB Start

This directory is the project knowledge base for coding agents.
It is an agent-facing index and distilled knowledge layer, not a replacement
for human docs. When docs already exist, summarize only the durable facts agents
need and link back to the source.

## How To Read

1. Read this file first.
2. Read `routes.yaml` and choose only routes relevant to the current task.
   Use `map.md` only as the readable summary if that is faster.
3. Open candidate topic files and check `Summary` and `Read When`.
4. Continue into body text and related links only when they are clearly relevant.

## How To Write

Update this KB only when work creates or changes durable project knowledge:

- Architecture boundaries or module responsibilities
- Design decisions and reasons
- Project conventions, naming rules, or code style
- Debugging conclusions and known failures
- Local development, test, deployment, or integration workflows
- Constraints future agents should not rediscover

Prefer editing the relevant stable topic file. If the right location is unclear,
write a separate note in `inbox/`.

## Do Not Store

- Ordinary progress logs
- One-off chat summaries
- Secrets, tokens, cookies, credentials, or local-only state
- Unverified guesses unless clearly marked as pending verification
- Facts fully visible by opening a single file (cross-file structure, reasons,
  and decisions do belong here, even when the code "shows" them)
