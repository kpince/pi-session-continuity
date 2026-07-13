#!/usr/bin/env python3
"""Pi session continuity index/search helper.

Indexes local Pi JSONL sessions plus durable Codex/Pi memory markdown into a
small SQLite FTS database, then provides recent/search/summary commands.
Secrets are redacted before text is stored or printed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

HOME = Path(os.environ.get("HOME", Path.home())).expanduser()
PI_HOME = Path(os.environ.get("PI_HOME", HOME / ".pi" / "agent")).expanduser()
SESSIONS_DIR = Path(os.environ.get("PI_SESSIONS_DIR", PI_HOME / "sessions")).expanduser()
STATE_DIR = Path(os.environ.get("PI_CONTINUITY_STATE_DIR", PI_HOME / "session-continuity")).expanduser()
DB_PATH = STATE_DIR / "index.db"
_default_memory_dirs = [HOME / ".codex" / "memories", PI_HOME / "memories"]
MEMORY_DIRS = [
    Path(p).expanduser()
    for p in os.environ.get("PI_MEMORY_DIRS", os.pathsep.join(map(str, _default_memory_dirs))).split(os.pathsep)
    if p
]

SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|token|secret|password|passwd|authorization)(\s*[:=]\s*)([^\s'\"`]+)"),
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
]


def redact(text: str) -> str:
    for pat in SECRET_PATTERNS:
        if pat.pattern.startswith("(?i)"):
            text = pat.sub(r"\1\2[REDACTED]", text)
        else:
            text = pat.sub("[REDACTED]", text)
    return text


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS docs (id TEXT PRIMARY KEY, source TEXT, path TEXT, ts TEXT, kind TEXT, title TEXT, text TEXT, mtime REAL)")
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(id UNINDEXED, title, text, content='docs', content_rowid='rowid')")
    db.executescript(
        """
        CREATE TRIGGER IF NOT EXISTS docs_ai AFTER INSERT ON docs BEGIN
          INSERT INTO docs_fts(rowid, id, title, text) VALUES (new.rowid, new.id, new.title, new.text);
        END;
        CREATE TRIGGER IF NOT EXISTS docs_ad AFTER DELETE ON docs BEGIN
          INSERT INTO docs_fts(docs_fts, rowid, id, title, text) VALUES('delete', old.rowid, old.id, old.title, old.text);
        END;
        CREATE TRIGGER IF NOT EXISTS docs_au AFTER UPDATE ON docs BEGIN
          INSERT INTO docs_fts(docs_fts, rowid, id, title, text) VALUES('delete', old.rowid, old.id, old.title, old.text);
          INSERT INTO docs_fts(rowid, id, title, text) VALUES (new.rowid, new.id, new.title, new.text);
        END;
        """
    )
    return db


def text_from_content(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                t = item.get("type")
                if t in {"text", "input_text", "output_text"} and item.get("text"):
                    parts.append(str(item["text"]))
                elif t == "toolCall":
                    # Tool-call-only assistant turns are operational noise for continuity.
                    continue
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return ""


def session_docs(path: Path) -> Iterable[dict]:
    session_id = path.stem
    cwd = ""
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f, 1):
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("type") == "session":
                session_id = obj.get("id") or session_id
                cwd = obj.get("cwd") or ""
                continue
            if obj.get("type") != "message":
                continue
            msg = obj.get("message") or {}
            role = msg.get("role", "unknown")
            if role not in {"user", "assistant", "toolResult"}:
                continue
            text = redact(text_from_content(msg.get("content"))).strip()
            if not text:
                continue
            ts = obj.get("timestamp") or msg.get("timestamp") or ""
            title = f"{role} in {cwd or path.parent.name}"
            yield {
                "id": f"pi:{path}:{n}",
                "source": "pi-session",
                "path": str(path),
                "ts": str(ts),
                "kind": role,
                "title": title,
                "text": text,
                "mtime": path.stat().st_mtime,
            }


def memory_docs(path: Path) -> Iterable[dict]:
    raw = redact(path.read_text(encoding="utf-8", errors="replace"))
    chunks = []
    current_title = path.name
    current = []
    for line in raw.splitlines():
        if line.startswith("## ") and current:
            chunks.append((current_title, "\n".join(current).strip()))
            current = []
        if line.startswith("## "):
            current_title = line.strip("# ").strip() or path.name
        current.append(line)
    if current:
        chunks.append((current_title, "\n".join(current).strip()))
    for i, (title, text) in enumerate(chunks):
        if text:
            yield {
                "id": f"memory:{path}:{i}",
                "source": "memory",
                "path": str(path),
                "ts": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
                "kind": "memory",
                "title": title,
                "text": text,
                "mtime": path.stat().st_mtime,
            }


def upsert(db: sqlite3.Connection, doc: dict) -> None:
    db.execute(
        """INSERT INTO docs(id, source, path, ts, kind, title, text, mtime)
           VALUES(:id, :source, :path, :ts, :kind, :title, :text, :mtime)
           ON CONFLICT(id) DO UPDATE SET source=excluded.source,path=excluded.path,ts=excluded.ts,kind=excluded.kind,title=excluded.title,text=excluded.text,mtime=excluded.mtime""",
        doc,
    )


def cmd_index(args) -> None:
    db = connect()
    db.execute("DELETE FROM docs")
    count = 0
    for path in SESSIONS_DIR.glob("**/*.jsonl"):
        for doc in session_docs(path):
            upsert(db, doc)
            count += 1
    for d in MEMORY_DIRS:
        if d.is_dir():
            for path in d.glob("*.md"):
                for doc in memory_docs(path):
                    upsert(db, doc)
                    count += 1
    db.commit()
    (STATE_DIR / "last-index.txt").write_text(f"{iso_now()} indexed_or_updated={count}\n", encoding="utf-8")
    print(f"Indexed/updated {count} records into {DB_PATH}")


def snippet(text: str, terms: str = "", width: int = 280) -> str:
    clean = " ".join(text.split())
    pos = -1
    for term in re.findall(r"[\w.-]+", terms.lower()):
        pos = clean.lower().find(term)
        if pos >= 0:
            break
    if pos < 0:
        return clean[:width] + ("…" if len(clean) > width else "")
    start = max(0, pos - width // 3)
    out = clean[start:start + width]
    return ("…" if start else "") + out + ("…" if start + width < len(clean) else "")


def ensure_indexed() -> None:
    if not DB_PATH.exists():
        class A: pass
        cmd_index(A())


def fts_query(raw: str) -> str:
    """Return a conservative FTS5 query for user text."""
    terms = re.findall(r"[A-Za-z0-9_.-]+", raw)
    if not terms:
        return '""'
    return " OR ".join(f'"{t}"' for t in terms[:12])


def search_rows(db: sqlite3.Connection, query: str, limit: int):
    sql = """SELECT docs.source, docs.ts, docs.kind, docs.title, docs.path, docs.text
             FROM docs_fts JOIN docs ON docs_fts.rowid = docs.rowid
             WHERE docs_fts MATCH ? AND docs.kind != 'toolResult'
             ORDER BY bm25(docs_fts) LIMIT ?"""
    try:
        return db.execute(sql, (query, limit)).fetchall()
    except sqlite3.OperationalError:
        return db.execute(sql, (fts_query(query), limit)).fetchall()


def cmd_search(args) -> None:
    ensure_indexed()
    db = connect()
    q = args.query
    rows = search_rows(db, q, args.limit)
    if not rows:
        print(f"No matches for: {q}")
        return
    for i, (source, ts, kind, title, path, text) in enumerate(rows, 1):
        print(f"{i}. [{source}/{kind}] {ts} — {title}")
        print(f"   {path}")
        print(f"   {snippet(text, q)}\n")


def cmd_recall(args) -> None:
    """Emit a compact recall packet for the assistant to summarize."""
    ensure_indexed()
    db = connect()
    rows = search_rows(db, args.query, args.limit)
    print(f"Recall packet for: {args.query}")
    print(f"Generated: {iso_now()}")
    print("Sources: Pi sessions + durable memory markdown; likely secrets redacted.\n")
    if not rows:
        print("No matching prior work found.")
        return

    memory = [r for r in rows if r[0] == "memory"]
    sessions = [r for r in rows if r[0] != "memory"]

    if memory:
        print("Durable memory matches:")
        for i, (source, ts, kind, title, path, text) in enumerate(memory[: args.memory_limit], 1):
            print(f"- {title} ({path}, {ts})")
            print(f"  {snippet(text, args.query, args.width)}")
        print()

    if sessions:
        print("Prior session matches:")
        for i, (source, ts, kind, title, path, text) in enumerate(sessions, 1):
            role = kind
            print(f"- {ts} [{role}] {title}")
            print(f"  {snippet(text, args.query, args.width)}")
        print()

    print("Assistant instruction: summarize the relevant past work in 3-7 bullets, mention uncertainty, and cite paths only when useful.")


def cmd_recent(args) -> None:
    ensure_indexed()
    db = connect()
    rows = db.execute(
        "SELECT source, ts, kind, title, path, text FROM docs WHERE kind != 'toolResult' ORDER BY mtime DESC, ts DESC LIMIT ?",
        (args.limit,),
    ).fetchall()
    for i, (source, ts, kind, title, path, text) in enumerate(rows, 1):
        print(f"{i}. [{source}/{kind}] {ts} — {title}")
        print(f"   {snippet(text, '', 220)}")


def cmd_summary(args) -> None:
    # Refresh first so startup continuity never depends on a background service.
    if not args.no_index:
        cmd_index(args)
        print()
    curated = Path(__file__).with_name("last-session-summary.sh")
    if curated.exists():
        subprocess.run([str(curated)], check=False, env=os.environ.copy())
    print("\nRecent Pi session turns:")
    args.limit = getattr(args, "limit", 8)
    cmd_recent(args)


def cmd_watch(args) -> None:
    print(f"[{iso_now()}] starting Pi continuity watcher; db={DB_PATH}; interval={args.interval}s", flush=True)
    while True:
        try:
            cmd_index(args)
        except Exception as e:
            print(f"[{iso_now()}] index error: {e}", file=sys.stderr, flush=True)
        time.sleep(args.interval)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Index and search local Pi sessions/memory for continuity")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index").set_defaults(func=cmd_index)
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("--limit", type=int, default=8); s.set_defaults(func=cmd_search)
    rc = sub.add_parser("recall"); rc.add_argument("query"); rc.add_argument("--limit", type=int, default=12); rc.add_argument("--memory-limit", type=int, default=4); rc.add_argument("--width", type=int, default=420); rc.set_defaults(func=cmd_recall)
    r = sub.add_parser("recent"); r.add_argument("--limit", type=int, default=10); r.set_defaults(func=cmd_recent)
    sm = sub.add_parser("summary"); sm.add_argument("--limit", type=int, default=8); sm.add_argument("--no-index", action="store_true", help="use the existing index without refreshing"); sm.set_defaults(func=cmd_summary)
    w = sub.add_parser("watch"); w.add_argument("--interval", type=int, default=300); w.set_defaults(func=cmd_watch)
    args = p.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
