"""Render the verification result as machine lines, JSON and Markdown."""

from __future__ import annotations

from datetime import datetime, timezone


def _short(value, limit: int = 18) -> str:
    if value is None:
        return "-"
    text = str(value)
    return text if len(text) <= limit else text[:limit] + "..."


def machine_lines(report: dict) -> list:
    """Stable one-line-per-fact output used as drill evidence."""
    summary = report.get("summary", {})
    lines = [
        "VERDICT: " + str(report.get("verdict")),
        "READONLY: " + ("1" if report.get("readonly", True) else "0"),
    ]
    probe = report.get("readonly_probe") or {}
    if probe:
        lines += [
            "READONLY_ENFORCED_BY: " + str(probe.get("enforced_by", "-")),
            "PG_IS_IN_RECOVERY: " + str(probe.get("in_recovery", "-")),
            "WRITE_ATTEMPT: " + str(probe.get("attempt", "-")),
            "WRITE_REJECTED: " + str(probe.get("rejected", "-")),
            "READONLY_ASSERT: " + str(probe.get("assert", "-")),
        ]
    lines += [
        "TABLES_CHECKED: " + str(summary.get("tables", 0)),
        "TABLES_PASSED: " + str(summary.get("passed", 0)),
        "TABLES_FAILED: " + str(summary.get("failed", 0)),
    ]
    for entry in report.get("tables", []):
        for check, detail in entry.get("checks", {}).items():
            lines.append(
                "TABLE " + entry["name"] + " " + check
                + " expected=" + str(detail.get("expected"))
                + " actual=" + str(detail.get("actual"))
                + " " + str(detail.get("status"))
            )
    failed = report.get("failed_tables") or []
    lines.append("FAILED_TABLES: " + (", ".join(failed) if failed else "-"))
    return lines


def render_markdown(report: dict, *, snapshot: dict | None = None,
                    target_instance: str = "-", backend: str = "-",
                    generated_at: datetime | None = None) -> str:
    stamp = (generated_at or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    summary = report.get("summary", {})
    lines = [
        "# Restore consistency report",
        "",
        "- verdict: **" + str(report.get("verdict")) + "**",
        "- generated_at: " + stamp,
        "- target_instance: " + target_instance + " (" + backend + ")",
    ]
    if snapshot:
        lines.append("- snapshot_id: " + str(snapshot.get("snapshot_id", "-")))
        lines.append("- snapshot_captured_at: " + str(snapshot.get("captured_at", "-")))
        lines.append("- snapshot_source: " + str(snapshot.get("instance", "-")))
    lines += [
        "- tables_checked: " + str(summary.get("tables", 0))
        + " (passed " + str(summary.get("passed", 0))
        + ", failed " + str(summary.get("failed", 0)) + ")",
        "",
        "| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |",
        "| --- | --- | --- | --- | --- |",
    ]
    for entry in report.get("tables", []):
        checks = entry.get("checks", {})
        rows = checks.get("row_count", {})
        updated = checks.get("max_updated_at", {})
        head = checks.get("head_hash", {})
        lines.append(
            "| " + entry["name"]
            + " | " + str(rows.get("expected")) + " / " + str(rows.get("actual"))
            + " | " + _short(updated.get("expected"), 26) + " / " + _short(updated.get("actual"), 26)
            + " | " + _short(head.get("expected")) + " / " + _short(head.get("actual"))
            + " | **" + str(entry["status"]) + "** |"
        )
    failed = report.get("failed_tables") or []
    lines += ["", "Failed tables: " + (", ".join(failed) if failed else "none"), ""]
    return "\n".join(lines)
