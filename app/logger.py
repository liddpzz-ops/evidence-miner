"""Transcript logger: append-only JSONL audit trail of the agent run.

Every meaningful event (run start, evidence collected, relevance scored,
kill switch tripped, run finished) lands here with a UTC timestamp, so a
human can replay exactly what the agent did and why it stopped.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone


class TranscriptLogger:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._fh = open(path, "a", encoding="utf-8")

    def log(self, event: str, **data) -> None:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "event": event,
            **data,
        }
        self._fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()

    def __enter__(self) -> "TranscriptLogger":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
