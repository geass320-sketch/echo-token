"""Private SQLite storage with atomic import and explicit lesson state changes."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import uuid

from .models import EchoError, normalize_event, string_list, text
from .privacy import redact


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.path, timeout=10)
        self.db.row_factory = sqlite3.Row
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass  # Windows access control is inherited from the user's folder.
        self.db.execute("PRAGMA foreign_keys = ON")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            self.close()
            raise EchoError("unsupported database version; use a matching Echo Token version")
        if version == 0 and self.db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' LIMIT 1").fetchone():
            self.close()
            raise EchoError("selected database already contains unrelated tables; choose a new Echo Token database")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, project TEXT NOT NULL,
                fingerprint TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS events_by_day ON events(timestamp, project);
            CREATE TABLE IF NOT EXISTS event_locations (
                event_id TEXT NOT NULL REFERENCES events(id), file TEXT NOT NULL,
                line INTEGER NOT NULL, UNIQUE(event_id, file, line));
            CREATE TABLE IF NOT EXISTS lessons (
                id TEXT PRIMARY KEY, project TEXT NOT NULL, scope TEXT NOT NULL,
                state TEXT NOT NULL, text TEXT NOT NULL, tags TEXT NOT NULL,
                evidence TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS lesson_history (
                id INTEGER PRIMARY KEY, lesson_id TEXT NOT NULL REFERENCES lessons(id),
                action TEXT NOT NULL, actor TEXT NOT NULL, detail TEXT NOT NULL,
                created_at TEXT NOT NULL);
            PRAGMA user_version = 1;
        """)

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def ingest(self, events):
        inserted = duplicates = 0
        with self.db:
            for raw in events:
                event = normalize_event(raw)
                identifiers = [event[field] for field in ("id", "source", "session_id", "project", "task_id")]
                if event["usage"]:
                    identifiers.append(event["usage"]["scope"])
                if event["decision"]:
                    identifiers.append(event["decision"]["key"])
                if any(value != redact(value) for value in identifiers):
                    raise EchoError("use opaque non-sensitive identifiers; redacting an identity could merge unrelated records")
                provenance = event.pop("provenance", None)
                fingerprint = hashlib.sha256(dumps(event).encode("utf-8")).hexdigest()
                event = redact(event)
                identifier = event["id"]
                old = self.db.execute("SELECT fingerprint FROM events WHERE id = ?", (identifier,)).fetchone()
                if old:
                    if old["fingerprint"] != fingerprint:
                        raise EchoError("event ID collision: same ID has different content; no rows imported")
                    duplicates += 1
                else:
                    self.db.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?)",
                                    (identifier, event["timestamp"], event["project"], fingerprint, dumps(event)))
                    inserted += 1
                if provenance:
                    provenance = redact(provenance)
                    self.db.execute("INSERT OR IGNORE INTO event_locations VALUES (?, ?, ?)",
                                    (identifier, provenance["file"], provenance["line"]))
        if inserted + duplicates == 0:
            raise EchoError("no supported events found in the selected input")
        return {"inserted": inserted, "duplicates": duplicates, "total": inserted + duplicates}

    def events(self, project=None):
        query, args = "SELECT payload FROM events", ()
        if project is not None:
            query, args = query + " WHERE project = ?", (project,)
        return [json.loads(row["payload"]) for row in self.db.execute(query + " ORDER BY timestamp, rowid", args)]

    def event(self, identifier):
        row = self.db.execute("SELECT payload FROM events WHERE id = ?", (identifier,)).fetchone()
        if not row:
            raise EchoError("evidence event ID not found in this database")
        return json.loads(row["payload"])

    def locations(self, identifiers):
        return {identifier: [dict(row) for row in self.db.execute(
            "SELECT file, line FROM event_locations WHERE event_id = ? ORDER BY file, line", (identifier,))]
                for identifier in identifiers}

    def lesson(self, identifier):
        row = self.db.execute("SELECT * FROM lessons WHERE id = ?", (identifier,)).fetchone()
        if not row:
            raise EchoError("lesson ID not found")
        lesson = dict(row)
        for field in ("tags", "evidence"):
            lesson[field] = json.loads(lesson[field])
        lesson["history"] = [dict(r) for r in self.db.execute(
            "SELECT action, actor, detail, created_at FROM lesson_history WHERE lesson_id = ? ORDER BY id", (identifier,))]
        for item in lesson["history"]:
            item["detail"] = json.loads(item["detail"])
        return lesson

    def _history(self, identifier, action, actor, detail):
        self.db.execute("INSERT INTO lesson_history (lesson_id, action, actor, detail, created_at) VALUES (?, ?, ?, ?, ?)",
                        (identifier, action, redact(text(actor, "actor", 512)), dumps(redact(detail)), now()))

    def _evidence(self, identifiers, project=None, verified=False):
        identifiers = string_list(identifiers, "evidence")
        if not identifiers:
            raise EchoError("at least one evidence event ID is required")
        for identifier in identifiers:
            event = self.event(identifier)
            if project is not None and event["project"] != project:
                raise EchoError("evidence must belong to the specified project")
            if verified and event["status"] != "verified":
                raise EchoError("validation requires evidence events explicitly marked verified")
        return identifiers

    def propose(self, lesson_text, project, evidence, tags=None, scope="project"):
        project = text(project, "project", 512)
        if scope not in {"project", "global"}:
            raise EchoError("lesson scope must be project or global")
        evidence = self._evidence(evidence, project)
        identifier = "lesson-" + uuid.uuid4().hex[:12]
        with self.db:
            self.db.execute("INSERT INTO lessons VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (identifier, project, scope, "candidate", redact(text(lesson_text, "lesson text")),
                             dumps(redact(string_list(tags or [], "tags"))), dumps(evidence), now()))
            self._history(identifier, "proposed", "local", {"evidence": evidence, "scope": scope})
        return self.lesson(identifier)

    def validate_lesson(self, identifier, evidence, actor):
        lesson = self.lesson(identifier)
        if lesson["state"] not in {"candidate", "validated"}:
            raise EchoError("only candidate or validated lessons can be validated")
        evidence = self._evidence(evidence, lesson["project"], verified=True)
        with self.db:
            changed = self.db.execute("UPDATE lessons SET state = 'validated' WHERE id = ? AND state IN ('candidate', 'validated')", (identifier,))
            if changed.rowcount != 1:
                raise EchoError("lesson state changed; inspect its current history before retrying")
            self._history(identifier, "validated", actor, {"evidence": evidence})
        return self.lesson(identifier)

    def approve(self, identifier, actor):
        if self.lesson(identifier)["state"] != "validated":
            raise EchoError("only validated lessons can be approved; approval cannot replace validation")
        with self.db:
            changed = self.db.execute("UPDATE lessons SET state = 'active' WHERE id = ? AND state = 'validated'", (identifier,))
            if changed.rowcount != 1:
                raise EchoError("lesson state changed; inspect its current history before retrying")
            self._history(identifier, "approved", actor, {})
        return self.lesson(identifier)

    def retrieve(self, project, query="", include_global=False, limit=5):
        project = text(project, "project", 512)
        if type(limit) is not int or not 1 <= limit <= 100:
            raise EchoError("limit must be between 1 and 100")
        rows = self.db.execute("SELECT id FROM lessons WHERE state = 'active' AND "
                               "(project = ? OR (scope = 'global' AND ?)) ORDER BY created_at DESC, id",
                               (project, bool(include_global)))
        words = re.findall(r"\w+", query.casefold())
        results = []
        for row in rows:
            lesson = self.lesson(row["id"])
            haystack = (lesson["text"] + " " + " ".join(lesson["tags"])).casefold()
            score = sum(word in haystack for word in words)
            if words and not score:
                continue
            lesson["match_score"] = score
            results.append(lesson)
        results.sort(key=lambda x: x["match_score"], reverse=True)
        return results[:limit]

    def outcome(self, identifier, project, evidence, result, actor="local"):
        lesson = self.lesson(identifier)
        if lesson["state"] != "active":
            raise EchoError("reuse outcomes require an active lesson")
        if lesson["project"] != project and lesson["scope"] != "global":
            raise EchoError("project-scoped lesson cannot be reused in another project")
        if result not in {"helped", "neutral", "failed"}:
            raise EchoError("outcome must be helped, neutral or failed")
        evidence = self._evidence(evidence, project, verified=True)
        with self.db:
            self._history(identifier, "outcome", actor, {"project": project, "evidence": evidence, "result": result})
        return self.lesson(identifier)

    def revoke(self, identifier, reason, actor):
        self.lesson(identifier)
        reason = text(reason, "revocation reason")
        with self.db:
            self.db.execute("UPDATE lessons SET state = 'revoked' WHERE id = ?", (identifier,))
            self._history(identifier, "revoked", actor, {"reason": reason})
        return self.lesson(identifier)
