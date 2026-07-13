# Pi Session Continuity

Local, inspectable memory recall for [Pi](https://github.com/badlogic/pi-mono)
using Python, SQLite FTS5, Pi session JSONL, and durable Markdown notes.
No hosted memory service or API key is required.

## What it does

- Indexes local Pi conversations and Markdown memory files.
- Provides full-text search, compact recall packets, recent turns, and startup summaries.
- Redacts common credential patterns before storing indexed text.
- Keeps the generated database and all source memory local.

## Install in Pi

```bash
pi install git:github.com/kpince/pi-session-continuity
```

Restart Pi after installation. Pi discovers the bundled `session-continuity`
skill automatically. You can force-load it with:

```text
/skill:session-continuity
```

Until the GitHub repository exists, this package can be tested locally:

```bash
pi install /path/to/pi-session-continuity
```

## Usage

From `skills/session-continuity`:

```bash
./scripts/pi-continuity.py summary --limit 8
./scripts/pi-continuity.py search "topic" --limit 8
./scripts/pi-continuity.py recall "topic" --limit 12
./scripts/pi-continuity.py recent --limit 10
```

The first command and each subsequent `summary` refresh the index. A background
service is not required.

### Optional `pi-recall` command

From the repository checkout:

```bash
./scripts/install-cli.sh
pi-recall "topic" --limit 12
```

## Data sources and storage

Defaults:

| Purpose | Path |
|---|---|
| Pi sessions | `~/.pi/agent/sessions/**/*.jsonl` |
| Durable notes | `~/.codex/memories/*.md` |
| Additional notes | `~/.pi/agent/memories/*.md` |
| Generated index | `~/.pi/agent/session-continuity/index.db` |

Environment overrides are documented in
[`skills/session-continuity/SKILL.md`](skills/session-continuity/SKILL.md).

## Privacy

The repository contains code only. Do **not** commit generated databases,
JSONL sessions, Markdown memories, logs, `.env` files, or credentials. Basic
redaction is defense in depth and cannot guarantee removal of every secret or
private detail.

## Requirements

- Pi
- Python 3.9+
- Python's SQLite build with FTS5 enabled
- Bash for the curated startup summary helper

## Uninstall

```bash
pi remove git:github.com/kpince/pi-session-continuity
rm -f ~/.local/bin/pi-recall
```

The generated local index is intentionally retained. Delete it separately if desired:

```bash
rm -rf ~/.pi/agent/session-continuity
```
