"""Target-time parsing: ISO 8601 in Beijing time to an aware UTC instant.

Operators always write the drill target time in Beijing time (UTC+08:00). A
value without an explicit offset is interpreted as Beijing time, which is what
the runbook tells people to type.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

BEIJING = timezone(timedelta(hours=8), name="Asia/Shanghai")
UTC = timezone.utc

_ISO_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d{1,9})?)?(Z|[+-]\d{2}:?\d{2})?$"
)
_OFFSET_NO_COLON_RE = re.compile(r"([+-])(\d{2})(\d{2})$")


class TimeParseError(ValueError):
    """Raised when a target time cannot be parsed or is outside the window."""


def parse_target_time(text: str, *, now: datetime | None = None,
                      retention_days: int = 0,
                      allow_future: bool = False) -> datetime:
    """Parse an ISO 8601 target time and return it as an aware UTC datetime.

    ``now`` is injectable so window checks stay deterministic in tests.
    """
    raw = (text or "").strip()
    if not raw:
        raise TimeParseError(
            "target time is empty; expected ISO 8601 such as 2026-12-11T16:00:00+08:00"
        )
    if not _ISO_RE.match(raw):
        raise TimeParseError(
            f"cannot parse target time {raw!r}; expected ISO 8601 such as 2026-12-11T16:00:00+08:00"
        )

    normalized = raw.replace(" ", "T")
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    without_colon = _OFFSET_NO_COLON_RE.search(normalized)
    if without_colon:
        head = normalized[: without_colon.start()]
        normalized = (head + without_colon.group(1)
                      + without_colon.group(2) + ":" + without_colon.group(3))

    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:  # pragma: no cover - the regex filters first
        raise TimeParseError(f"cannot parse target time {raw!r}: {exc}") from exc

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=BEIJING)
    utc = parsed.astimezone(UTC)

    if now is not None:
        ref = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
        ref = ref.astimezone(UTC)
        if not allow_future and utc > ref + timedelta(seconds=60):
            raise TimeParseError(
                f"target time {raw} is in the future; newest recoverable point is {iso_utc(ref)}"
            )
        if retention_days and utc < ref - timedelta(days=retention_days):
            raise TimeParseError(
                f"target time {raw} is older than the {retention_days}-day retention window"
            )
    return utc


def iso_utc(value: datetime) -> str:
    """Format an aware datetime as ``2026-12-11T04:30:00Z``."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_beijing(value: datetime) -> str:
    """Format an aware datetime as ``2026-12-11T12:30:00+08:00``."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(BEIJING).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def utc_now() -> datetime:
    return datetime.now(tz=UTC)
