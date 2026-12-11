"""Tell a pg_dump custom-format archive from the other logical dumps.

The RSTOR4/RSTOR3 envelope wraps the payload but never rewrites it: the bytes
that come out of decrypt_bytes are the bytes the backup job produced. For the
custom branch that payload is a genuine pg_dump -Fc archive, and the drill
records the evidence for that claim instead of asking the reader to trust a
filename suffix.

A custom-format archive starts with the ASCII magic PGDMP followed by a fixed
header:

    offset 0..4   "PGDMP"
    offset 5      archive major version
    offset 6      archive minor version
    offset 7      archive revision
    offset 8      intSize   -- bytes of an int on the writing machine
    offset 9      offSize   -- bytes of a file offset
    offset 10     format    -- 1 = custom, 2 = files, 3 = tar, 4 = null

pg_restore --list prints the same numbers in its header comment
("Dump Version: 1.13-0", "Integer: 4 bytes", "Offset: 8 bytes",
"Format: CUSTOM"), so the two readings can be cross-checked. Parsing the
header is not a substitute for pg_restore: it is how the kit refuses to hand a
non-archive to pg_restore, and how the evidence log shows what was handed over.
"""

from __future__ import annotations

from .errors import BackendError

CUSTOM_MAGIC = b"PGDMP"
SQLITE_MAGIC = b"SQLite format 3\x00"
FORMAT_NAMES = {1: "CUSTOM", 2: "FILES", 3: "TAR", 4: "NULL"}
HEADER_LEN = 11


def detect_format(payload: bytes) -> str:
    """Return "custom", "sqlite" or "sql" for a decrypted dump payload."""
    if payload.startswith(CUSTOM_MAGIC):
        return "custom"
    if payload.startswith(SQLITE_MAGIC):
        return "sqlite"
    if not payload:
        raise BackendError("empty dump payload")
    try:
        payload[:2048].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BackendError(
            "unrecognised dump payload: no PGDMP magic, no SQLite header, "
            "and not UTF-8 text") from exc
    return "sql"


def describe_custom(payload: bytes) -> dict:
    """Read the fixed pg_dump archive header; never trusts the file suffix."""
    if not payload.startswith(CUSTOM_MAGIC):
        raise BackendError(
            "not a pg_dump custom-format archive: the payload does not start "
            "with the PGDMP magic")
    if len(payload) < HEADER_LEN:
        raise BackendError("truncated pg_dump archive header")
    vmaj, vmin, vrev = payload[5], payload[6], payload[7]
    int_size, off_size, fmt = payload[8], payload[9], payload[10]
    return {
        "format": FORMAT_NAMES.get(fmt, "UNKNOWN(" + str(fmt) + ")"),
        "format_code": fmt,
        "archive_version": "%d.%d-%d" % (vmaj, vmin, vrev),
        "int_size": int_size,
        "off_size": off_size,
        "payload_bytes": len(payload),
    }


def summary_line(payload: bytes) -> str:
    """One machine line describing the archive, used by the CLI and evidence."""
    info = describe_custom(payload)
    return ("pg_dump archive v" + info["archive_version"] + " "
            + info["format"] + " int=" + str(info["int_size"])
            + " off=" + str(info["off_size"]) + " bytes="
            + str(info["payload_bytes"]))
