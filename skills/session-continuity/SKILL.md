---
name: session-continuity
description: "Use at the beginning of every session, or when asked about prior work, to index and search local Pi JSONL sessions and durable Markdown notes with SQLite FTS5."
compatibility: "Requires Python 3 with SQLite FTS5; designed for Pi on Linux/macOS."
---

# Session Continuity

This skill provides local recall without a hosted memory service or API key.
It indexes Pi JSONL sessions and durable Markdown notes into a local SQLite
FTS5 database. Source sessions and memory notes remain on the machine.

## Startup

Run from this skill directory:

```bash
./scripts/pi-continuity.py summary --limit 8
```

`summary` refreshes the local index before printing the latest durable work,
current status, preferences, and recent Pi turns.

## Search and Recall

```bash
./scripts/pi-continuity.py search "query terms" --limit 8
./scripts/pi-continuity.py recall "query terms" --limit 12
./scripts/pi-continuity.py recent --limit 10
./scripts/pi-continuity.py index
```

Use `recall` when the user asks what happened around a topic, project, file,
or earlier task. Summarize the packet concisely and state uncertainty.

## Optional Watcher

A foreground watcher can refresh the index periodically:

```bash
./scripts/pi-continuity.py watch --interval 300
```

A watcher is optional because `summary` refreshes the index automatically.

## Default Paths

- Pi home: `~/.pi/agent` or `$PI_HOME`
- Sessions: `$PI_HOME/sessions`
- Index: `$PI_HOME/session-continuity/index.db`
- Markdown: `~/.codex/memories/*.md` and `$PI_HOME/memories/*.md`

Overrides:

- `PI_SESSIONS_DIR`
- `PI_CONTINUITY_STATE_DIR`
- `PI_MEMORY_DIRS` (colon-separated on Linux/macOS)
- `PI_DURABLE_MEMORY_DIR` (curated startup summary source)

## Privacy and Safety

- Never commit or copy session JSONL, index databases, memory notes, or secrets.
- Search results may contain private user content even though common credential
  patterns are redacted before indexing.
- Treat redaction as defense in depth, not a guarantee.
- Respect boundaries recorded in the user's profile and durable notes.
