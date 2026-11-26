"""Logging setup with secret redaction (the data.gov.in API key must never reach logs)."""
from __future__ import annotations

import logging
import re

_KEY_PATTERN = re.compile(r"(api[-_]key=)[^&\s'\"]+", re.IGNORECASE)


def redact(text: str, secrets: list[str | None] | None = None) -> str:
    """Remove api-key query values and any explicitly provided secret strings from text."""
    if not text:
        return text
    out = _KEY_PATTERN.sub(r"\1***", str(text))
    for s in secrets or []:
        if s:
            out = out.replace(s, "***")
    return out


class RedactingFilter(logging.Filter):
    def __init__(self, secrets: list[str | None]):
        super().__init__()
        self._secrets = [s for s in secrets if s]

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:  # pragma: no cover - defensive
            return True
        record.msg = redact(msg, self._secrets)
        record.args = ()
        return True


def configure_logging(level: str = "INFO", secrets: list[str | None] | None = None) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    handler.addFilter(RedactingFilter(secrets or []))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    # httpx logs full request URLs (which contain the api-key) at INFO.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
