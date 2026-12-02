"""Read explicitly selected local JSONL files without executing their contents.

The Codex adapter targets a *subset* of its internal rollout format, not a stable
public export API. See examples/README.md for version and coverage information.
"""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Iterator
import warnings

from .privacy import redact_text


class AdapterWarning(UserWarning):
    """Coverage information for unsupported records, with no record contents."""


def _error(path: Path, line: int, reason: str) -> ValueError:
    return ValueError(f"{redact_text(path.name)}:{line}: {reason}")


def _reject_constant(_: str) -> None:
    raise ValueError("non-finite JSON number")


def _unique_keys(items: list[tuple[str, Any]]) -> dict:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _records(path: Path) -> Iterator[tuple[int, dict]]:
    try:
        with path.open("r", encoding="utf-8-sig") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                if len(line) > 8 * 1024 * 1024:
                    raise _error(path, number, "record exceeds the 8 MiB line limit")
                try:
                    record = json.loads(line, object_pairs_hook=_unique_keys, parse_constant=_reject_constant)
                except (json.JSONDecodeError, ValueError, RecursionError):
                    raise _error(path, number, "invalid JSON object (including an incomplete last line)") from None
                if not isinstance(record, dict):
                    raise _error(path, number, "expected a JSON object")
                yield number, record
    except UnicodeError:
        raise _error(path, 0, "expected UTF-8 text") from None
    except OSError:
        raise _error(path, 0, "could not read the selected file") from None


def _datetime(value: Any, path: Path, number: int) -> datetime:
    try:
        if not isinstance(value, str):
            raise ValueError
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed
    except (ValueError, TypeError):
        raise _error(path, number, "timestamp must be ISO 8601 with an explicit timezone") from None


def _warning(path: Path, number: int, message: str) -> None:
    warnings.warn(f"{redact_text(path.name)}:{number}: {message}", AdapterWarning, stacklevel=3)


def _id(session: str, task: str, record: dict) -> str:
    # Source contents never appear in the ID. Exclude file/line so copies of the
    # same record are idempotent; retain timestamp/type to preserve repeated work.
    canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    # Some message payloads omit turn_id, so the enclosing turn must contribute
    # to identity. Identical short replies in distinct turns are distinct events.
    digest = hashlib.sha256((session + "\0" + task + "\0" + canonical).encode("utf-8")).hexdigest()[:32]
    return "codex-" + digest


def _base(path: Path, number: int, record: dict, session: str, project: str, task: str) -> dict:
    return {
        "schema_version": 1,
        "id": _id(session, task, record),
        "source": "codex",
        "session_id": session,
        "project": project,
        "task_id": task,
        "timestamp": record["timestamp"],
        "kind": "message",
        "summary": "",
        "status": "reported",
        "evidence": [],
        "usage": None,
        "duration_ms": None,
        "tags": [],
        "provenance": {"file": path.name, "line": number},
    }


_CONTEXT_TAGS = (
    "environment_context", "user_instructions", "environments_instructions",
    "apps_instructions", "catalog_apps_instructions", "skills_instructions",
    "plugins_instructions", "tools", "collaboration_mode", "multi_agent_mode",
    "realtime_conversation", "context_window", "context_window_guidance",
)
_TAG_NAMES = "|".join(_CONTEXT_TAGS)
_CONTEXT_BLOCK = re.compile(r"(?ms)^[ \t]*<(" + _TAG_NAMES + r")>.*?</\1>[ \t]*(?:\r?\n)?")
_CONTEXT_REMAINDER = re.compile(r"</?(?:" + _TAG_NAMES + r")(?:\s[^<>]*?)?>")
_USER_PREFIX = "## My request for Codex:"


def _visible_user_text(text: str) -> str | None:
    """Remove exact known host wrappers without interpreting their contents.

    An unmatched/nested wrapper is intentionally not repaired or guessed. A
    caller emits a coverage warning instead of importing uncertain host text.
    """
    cleaned, removed = _CONTEXT_BLOCK.subn("", text)
    if _CONTEXT_REMAINDER.search(cleaned):
        return None
    cleaned = cleaned.strip()
    if cleaned.startswith(_USER_PREFIX):
        cleaned = cleaned[len(_USER_PREFIX):].strip()
    elif removed and _USER_PREFIX in cleaned:
        # Match Codex's documented prefix stripping only when a known host
        # context wrapper establishes that this is a wrapped input record.
        cleaned = cleaned.split(_USER_PREFIX, 1)[1].strip()
    if removed and not cleaned:
        return None
    return cleaned


def _message(payload: dict) -> tuple[str, str | None] | None:
    """Only visible user/assistant text; never import instructions or reasoning."""
    if payload.get("type") in {"user_message", "agent_message"}:
        role = "user" if payload["type"] == "user_message" else "assistant"
        value = payload.get("message")
        if not isinstance(value, str):
            return None
        return role, _visible_user_text(value) if role == "user" else value
    if payload.get("type") == "message" and payload.get("role") in {"user", "assistant"}:
        if payload.get("channel") in {"analysis", "reasoning"} or payload.get("phase") in {"analysis", "reasoning"}:
            return None
        content = payload.get("content", [])
        if not isinstance(content, list):
            return None
        text = "\n".join(
            part["text"] for part in content
            if isinstance(part, dict) and part.get("type") in {"input_text", "output_text", "text"}
            and isinstance(part.get("text"), str)
        )
        return payload["role"], _visible_user_text(text) if payload["role"] == "user" else text
    return None


def _codex(path: Path, project: str | None) -> Iterator[dict]:
    session: str | None = None
    task = "session"
    model: str | None = None
    emitted = 0
    # Pair exact mirror messages within a short interval, regardless of whether
    # response_item or event_msg was written first. Keep the first representation
    # so an appended mirror cannot change a previously imported event's ID.
    mirrors: dict[tuple, deque] = defaultdict(deque)
    for number, record in _records(path):
        when = _datetime(record.get("timestamp"), path, number)
        kind = record.get("type")
        payload = record.get("payload")
        if not isinstance(kind, str) or not isinstance(payload, dict):
            raise _error(path, number, "expected a Codex rollout type/payload object")
        if kind == "session_meta":
            candidate = payload.get("id") or payload.get("session_id")
            if not isinstance(candidate, str) or not candidate:
                raise _error(path, number, "session_meta needs a nonempty thread id")
            if session is not None and candidate != session:
                raise _error(path, number, "multiple thread ids in one rollout are unsupported")
            session = candidate
            continue
        if session is None:
            raise _error(path, number, "session_meta must precede rollout events")
        if kind == "turn_context":
            if isinstance(payload.get("turn_id"), str) and payload["turn_id"]:
                task = payload["turn_id"]
            if isinstance(payload.get("model"), str):
                model = payload["model"]
            continue
        if kind == "token_usage_record":
            _warning(path, number, "token_usage_record is not counted; this adapter uses token_count cumulative totals only")
            continue
        if kind in {"compacted", "dynamic_tools_updated", "inter_agent_communication_metadata",
                    "world_state", "security_risk_score", "retained_context", "realtime_item"}:
            # These may contain policies, hidden reasoning or environment state.
            continue
        if kind not in {"event_msg", "response_item"}:
            _warning(path, number, "unsupported Codex top-level record skipped")
            continue
        if kind == "event_msg" and isinstance(payload.get("turn_id"), str) and payload["turn_id"]:
            task = payload["turn_id"]
        subtype = payload.get("type")
        if kind == "event_msg" and subtype == "token_count":
            info = payload.get("info")
            if info is None:
                _warning(path, number, "token_count has no accounting information; no zero usage is invented")
                continue
            if not isinstance(info, dict):
                raise _error(path, number, "token_count info must be an object or null")
            total = info.get("total_token_usage")
            if not isinstance(total, dict):
                _warning(path, number, "token_count lacks cumulative totals; last_token_usage alone is not counted")
                continue
            values = {name: total.get(name) for name in ("input_tokens", "output_tokens", "cached_input_tokens")}
            if any(value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0)
                   for value in values.values()):
                raise _error(path, number, "token counters must be nonnegative integers or null")
            event = _base(path, number, record, session, project or "unassigned", task)
            event.update(kind="usage", summary="Codex 累计 Token 观测")
            event["usage"] = {
                **values, "cost": None, "currency": None, "basis": "cumulative",
                "scope": f"codex:{session}", "model": model,
            }
            event["tags"] = ["codex-rollout", "cumulative-observation"]
            emitted += 1
            yield event
            continue
        message = _message(payload)
        if message is not None:
            role, text = message
            if text is None:
                _warning(path, number, "user message has context-only or incomplete host wrappers; visible text not imported")
                continue
            if not text.strip():
                continue
            key = (task, role, text)
            queue = mirrors[key]
            while queue and (when - queue[0][1]).total_seconds() > 2:
                queue.popleft()
            counterpart = next((index for index, item in enumerate(queue)
                                if item[0] != kind and abs((when - item[1]).total_seconds()) <= 2), None)
            if counterpart is not None:
                del queue[counterpart]
                continue
            queue.append((kind, when))
            event = _base(path, number, record, session, project or "unassigned", task)
            event["summary"] = text
            event["tags"] = ["codex-rollout", f"role:{role}"]
            emitted += 1
            yield event
            continue
        if kind == "response_item" and subtype in {
            "message", "reasoning", "function_call", "function_call_output", "custom_tool_call",
            "custom_tool_call_output", "web_search_call", "image_generation_call", "compaction",
        }:
            continue
        if kind == "event_msg" and subtype in {
            "task_started", "task_complete", "turn_started", "turn_complete", "agent_reasoning",
            "agent_reasoning_raw_content", "agent_reasoning_section_break", "agent_message_delta",
            "user_message_delta", "token_usage", "exec_command_begin", "exec_command_end",
            "exec_command_output_delta", "patch_apply_begin", "patch_apply_end", "mcp_tool_call_begin",
            "mcp_tool_call_end", "item_started", "item_completed", "context_compacted",
            "thread_rolled_back", "session_configured", "turn_aborted", "warning", "error",
        }:
            continue
        _warning(path, number, "unsupported Codex payload skipped")
    if emitted == 0:
        raise _error(path, 0, "no supported message or cumulative usage records were found")


def read_events(path: Path, format: str, project: str | None = None) -> Iterator[dict]:
    """Parse one file; callers must validate, redact and store transactionally.

    No directory discovery, network access, code evaluation or source mutation.
    A partially written final line aborts the whole import through ValueError.
    """
    path = Path(path)
    if format == "codex":
        yield from _codex(path, project)
    elif format == "generic":
        count = 0
        for number, record in _records(path):
            _datetime(record.get("timestamp"), path, number)
            if "project" not in record and project is not None:
                record["project"] = project
            record.setdefault("provenance", {"file": path.name, "line": number})
            count += 1
            yield record
        if count == 0:
            raise _error(path, 0, "no JSONL events were found")
    else:
        raise ValueError("unsupported format; choose generic or codex")
