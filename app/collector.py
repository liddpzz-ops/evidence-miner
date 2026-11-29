"""Evidence collector: fetch public text from URLs or local files.

Stdlib only (urllib). Every fetch is size-capped and hashed so the
transcript can prove exactly what the agent saw.
"""

from __future__ import annotations

import hashlib
import os
import re
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone

MAX_BYTES = 200_000
USER_AGENT = "EvidenceMiner/0.1 (Agentware Hackathon; stdlib urllib)"
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


@dataclass
class Evidence:
    source: str
    kind: str  # "url" or "file"
    fetched_at: str
    sha256: str
    chars: int
    text: str = field(repr=False)

    def to_meta(self) -> dict:
        return {
            "source": self.source,
            "kind": self.kind,
            "fetched_at": self.fetched_at,
            "sha256": self.sha256,
            "chars": self.chars,
        }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(raw: str) -> str:
    # Crude HTML -> text: drop tags, collapse whitespace. Good enough for
    # relevance scoring; the raw hash above is taken from the cleaned text
    # so re-runs of the same page are comparable.
    text = _TAG_RE.sub(" ", raw)
    return _WS_RE.sub(" ", text).strip()


def fetch(source: str, timeout: float = 15.0) -> Evidence:
    """Fetch one source. Raises OSError/ValueError on failure."""
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_bytes = resp.read(MAX_BYTES + 1)
        kind = "url"
    else:
        path = source[7:] if source.startswith("file://") else source
        with open(path, "rb") as fh:
            raw_bytes = fh.read(MAX_BYTES + 1)
        kind = "file"
    if len(raw_bytes) > MAX_BYTES:
        raw_bytes = raw_bytes[:MAX_BYTES]
    text = _clean(raw_bytes.decode("utf-8", errors="replace"))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return Evidence(
        source=source,
        kind=kind,
        fetched_at=_now(),
        sha256=digest,
        chars=len(text),
        text=text,
    )


def resolve(source: str, base_dir: str) -> str:
    """Resolve a relative local path against the task file's directory."""
    if source.startswith(("http://", "https://", "file://")):
        return source
    if os.path.isabs(source):
        return source
    return os.path.join(base_dir, source)
