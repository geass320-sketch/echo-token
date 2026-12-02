"""Small, offline, best-effort redaction helpers.

This is a safety net, not a guarantee that a record contains no personal data.
Review a sanitized export before sharing it. Original files are never changed.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

REDACTED = "[REDACTED]"
_SECRET_KEYS = re.compile(
    r"^(?:api[_-]?key|access[_-]?token|refresh[_-]?token|auth(?:orization)?|"
    r"password|passwd|secret|client[_-]?secret|private[_-]?key|cookie|"
    r"set[_-]?cookie|credentials?|bearer|token|session[_-]?token|"
    r"[a-z][a-z0-9_-]*[_-](?:api[_-]?key|token|secret|password|private[_-]?key))$", re.IGNORECASE
)
_QUERY_SECRET_KEYS = re.compile(
    r"(?:^|[_-])(?:key|token|secret|password|signature|credential)(?:$|[_-])|"
    r"^(?:sig|auth|code|x-amz-.*|x-goog-.*)$", re.IGNORECASE
)
_SECRET_VALUES = [
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=\-]+", re.IGNORECASE),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{12,})\b"),
    re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"\bAKIA[A-Z0-9]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
]
_ASSIGNMENT = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|passwd|"
    r"client[_-]?secret|secret)\s*([=:])\s*([\"']?)([^\s,;\"'<>]+)(?:[\"']?)"
)
_EMAIL = re.compile(r"(?<![\w.+\-])[A-Za-z0-9.!#$%&'*+/=?^_`{|}~\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
_URL = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_HOME_PATH = re.compile(r"(?i)(?:[a-z]:[\\/]Users[\\/]|/Users/|/home/)[^\\/\s]+")


def _url(match: re.Match[str]) -> str:
    value = match.group(0)
    try:
        parts = urlsplit(value)
        netloc = parts.netloc
        if "@" in netloc:
            # Omit userinfo rather than inserting brackets into authority syntax.
            # This keeps the result a valid URL on repeated sanitization passes.
            netloc = netloc.rsplit("@", 1)[1]
        pairs = parse_qsl(parts.query, keep_blank_values=True)
        query = urlencode([
            (k, REDACTED if _QUERY_SECRET_KEYS.search(k) else _EMAIL.sub("[REDACTED_EMAIL]", v)) for k, v in pairs
        ])
        # A URL fragment is not necessarily public; redact it if it is a credential.
        fragment = parts.fragment
        if "=" in fragment and _QUERY_SECRET_KEYS.search(fragment.split("=", 1)[0]):
            fragment = REDACTED
        return urlunsplit((parts.scheme, netloc, parts.path, query, fragment))
    except ValueError:
        return "[REDACTED_URL]"


def redact_text(text: str) -> str:
    """Mask common secrets and direct identifiers without sending data anywhere."""
    text = _URL.sub(_url, text)
    for pattern in _SECRET_VALUES:
        text = pattern.sub(REDACTED, text)
    text = _ASSIGNMENT.sub(lambda m: m.group(1) + m.group(2) + REDACTED, text)
    text = _EMAIL.sub("[REDACTED_EMAIL]", text)
    text = _HOME_PATH.sub("[REDACTED_HOME]", text)
    return text


def redact(value: Any) -> Any:
    """Return a new recursively sanitized JSON-like value.

    Numeric accounting fields such as ``input_tokens`` are not secret keys.
    Keys are sanitized too, since untrusted logs may put identifiers in keys.
    """
    if isinstance(value, dict):
        return {
            redact_text(str(k)): REDACTED if _SECRET_KEYS.fullmatch(str(k)) else redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact(item) for item in value)
    if isinstance(value, str):
        return redact_text(value)
    return value
