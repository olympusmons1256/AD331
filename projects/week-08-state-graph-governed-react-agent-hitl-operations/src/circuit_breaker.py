from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping


def tool_call_fingerprint(tool_name: str, arguments: Mapping[str, object]) -> str:
    """Return a stable SHA-256 digest independent of mapping insertion order."""
    payload = json.dumps(
        {"tool": tool_name, "arguments": arguments},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def is_consecutive_duplicate(fingerprint: str, recent_fingerprints: list[str]) -> bool:
    return bool(recent_fingerprints and recent_fingerprints[-1] == fingerprint)
