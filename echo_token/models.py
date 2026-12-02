"""Strict validation for the portable event protocol. No model calls."""

from datetime import datetime, timedelta, timezone
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class EchoError(ValueError):
    """An expected input or state error safe to explain to the caller."""


def timestamp(value):
    if not isinstance(value, str):
        raise EchoError("timestamp must be an ISO 8601 string with timezone")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise EchoError("invalid ISO 8601 timestamp") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise EchoError("timestamp requires an explicit timezone")
    return result.astimezone(timezone.utc)


def timezone_for(name):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        if name in ("UTC", "Etc/UTC"):
            return timezone.utc
        if name == "Asia/Shanghai":
            # Modern China has used UTC+8 without DST since 1992. Historical
            # dates are rejected by report(), rather than silently misdated.
            return timezone(timedelta(hours=8), "Asia/Shanghai")
        raise EchoError("timezone unavailable; install tzdata or use UTC / Asia/Shanghai")


def text(value, field, limit=100000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise EchoError(f"{field} must be nonempty text (maximum {limit} characters)")
    return value.strip()


def string_list(value, field):
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise EchoError(f"{field} must be an array of nonempty strings")
    if len(value) > 1000:
        raise EchoError(f"{field} has too many entries")
    return list(dict.fromkeys(x.strip() for x in value))


def nonnegative(value, field, integer=False):
    if value is None:
        return None
    valid_type = type(value) is int if integer else type(value) in (int, float)
    if not valid_type or value < 0 or (type(value) is int and value > 2**63 - 1) or not math.isfinite(value):
        raise EchoError(f"{field} must be a finite nonnegative {'integer' if integer else 'number'} or null")
    return value


def normalize_event(raw):
    if not isinstance(raw, dict):
        raise EchoError("each event must be a JSON object")
    allowed = {"schema_version", "id", "source", "session_id", "project", "task_id", "timestamp", "kind",
               "summary", "status", "evidence", "usage", "duration_ms", "decision", "tags", "provenance"}
    if set(raw) - allowed:
        raise EchoError("event contains unsupported fields")
    if type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
        raise EchoError("schema_version must be 1")
    out = {"schema_version": 1}
    for field in ("id", "source", "session_id", "project", "task_id"):
        out[field] = text(raw.get(field), field, 512)
    out["timestamp"] = timestamp(raw.get("timestamp")).isoformat(timespec="microseconds")
    out["kind"] = raw.get("kind")
    if not isinstance(out["kind"], str) or out["kind"] not in {"message", "task", "decision", "artifact", "usage", "feedback"}:
        raise EchoError("unsupported event kind")
    out["summary"] = text(raw.get("summary"), "summary")
    out["status"] = raw.get("status", "reported")
    if not isinstance(out["status"], str) or out["status"] not in {"reported", "verified", "failed", "blocked"}:
        raise EchoError("unsupported event status")
    for field in ("evidence", "tags"):
        out[field] = string_list(raw.get(field, []), field)
    if out["status"] == "verified" and not out["evidence"]:
        raise EchoError("verified status requires at least one evidence reference")
    out["duration_ms"] = nonnegative(raw.get("duration_ms"), "duration_ms", True)
    out["usage"] = None
    if raw.get("usage") is not None:
        usage = raw["usage"]
        keys = {"input_tokens", "output_tokens", "cached_input_tokens", "cost", "currency", "basis", "scope", "model"}
        if not isinstance(usage, dict) or set(usage) - keys:
            raise EchoError("invalid usage fields")
        if not isinstance(usage.get("basis"), str) or usage["basis"] not in {"delta", "cumulative"}:
            raise EchoError("usage.basis must be delta or cumulative")
        u = {"basis": usage["basis"], "scope": text(usage.get("scope"), "usage.scope", 512)}
        for field in ("input_tokens", "output_tokens", "cached_input_tokens", "cost"):
            u[field] = nonnegative(usage.get(field), f"usage.{field}", field != "cost")
        for field in ("currency", "model"):
            u[field] = None if usage.get(field) is None else text(usage[field], f"usage.{field}", 256)
        if u["cost"] is not None and u["currency"] is None:
            raise EchoError("a reported cost requires an explicit currency")
        if u["cached_input_tokens"] is not None and u["input_tokens"] is not None and u["cached_input_tokens"] > u["input_tokens"]:
            raise EchoError("cached_input_tokens is a subset of input_tokens")
        out["usage"] = u
    if out["kind"] == "usage" and out["usage"] is None:
        raise EchoError("usage event requires usage fields, even when measured values are null")
    out["decision"] = None
    if raw.get("decision") is not None:
        decision = raw["decision"]
        if not isinstance(decision, dict) or set(decision) - {"key", "value", "supersedes"}:
            raise EchoError("invalid decision fields")
        out["decision"] = {"key": text(decision.get("key"), "decision.key", 512),
                           "value": text(decision.get("value"), "decision.value", 10000),
                           "supersedes": string_list(decision.get("supersedes", []), "decision.supersedes")}
        if out["id"] in out["decision"]["supersedes"]:
            raise EchoError("a decision cannot supersede itself")
    if out["kind"] == "decision" and out["decision"] is None:
        raise EchoError("decision event requires decision.key and decision.value")
    if raw.get("provenance") is not None:
        provenance = raw["provenance"]
        if not isinstance(provenance, dict) or set(provenance) - {"file", "line"}:
            raise EchoError("invalid provenance fields")
        line = nonnegative(provenance.get("line"), "provenance.line", True)
        if line is None or line < 1:
            raise EchoError("provenance.line must be a positive integer")
        out["provenance"] = {"file": text(provenance.get("file"), "provenance.file", 4096), "line": line}
    return out
