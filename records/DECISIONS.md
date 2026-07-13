# Decisions

## 2026-07-13 — Local and inspectable by default

Use SQLite FTS5 over local Pi JSONL and Markdown instead of requiring a hosted
memory API. Generated indexes and source memory are excluded from Git. The Pi
package ships as a skill and does not require a background service because the
startup summary refreshes its index.
