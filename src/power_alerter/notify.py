from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

_log = logging.getLogger(__name__)


def notify(subject: str, body: str) -> None:
    """Mock email: log a single structured line for journald / stdout."""
    payload = {
        "mock_email": True,
        "at": datetime.now(timezone.utc).isoformat(),
        "subject": subject,
        "body": body,
    }
    _log.warning("MOCK_EMAIL %s", json.dumps(payload, separators=(",", ":")))
