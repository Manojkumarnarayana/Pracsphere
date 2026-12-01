from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
APP = BACKEND / "app"
DOCS = ROOT / "docs"
OUTPUT = DOCS / "audits"


def add(findings, severity, category, path, message, evidence=None):
    findings.append(
        {
            "severity": severity,
            "category": category,
            "path": str(path),
            "message": message,
            "evidence": evidence,
        }
    )


def read(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return ""


def scan_runbooks(findings):
    required = [
        DOCS / "runbooks" / "BACKUP_RESTORE.md",
        DOCS / "runbooks" / "DISASTER_RECOVERY.md",
        DOCS / "runbooks" / "DEPENDENCY_FAILURE.md",
    ]

    rows = []

    for path in required:
        exists = path.exists()
        rows.append(
            {
                "file": str(path.relative_to(ROOT)),
                "exists": exists,
            }
        )

        if not exists:
            add(
                findings,
                "HIGH",
                "RUNBOOK",
                path.relative_to(ROOT),
                "Required resilience runbook is missing.",
            )

    if required[1].exists():
        text = read(required[1])

        if "RPO" not in text or "RTO" not in text:
            add(
                findings,
                "HIGH",
                "RPO_RTO",
                required[1].relative_to(ROOT),
                "Disaster recovery runbook does not explicitly define RPO/RTO concepts.",
            )

    return rows


def scan_http_timeouts(findings):
    rows = []

    request_markers = (
        "requests.get(",
        "requests.post(",
        "requests.put(",
        "requests.patch(",
        "requests.delete(",
        "httpx.get(",
        "httpx.post(",
        "httpx.AsyncClient(",
        "client.get(",
        "client.post(",
    )

    for path in APP.rglob("*.py"):
        text = read(path)

        # Match the HTTP client name as a whole word: pending_requests.get( is a
        # dict lookup, not an HTTP call.
        hits = [
            marker
            for marker in request_markers
            if re.search(r"(?<![\w.])" + re.escape(marker), text)
        ]

        if not hits:
            continue

        timeout_present = "timeout=" in text

        rows.append(
            {
                "file": str(path.relative_to(ROOT)),
                "request_markers": hits,
                "timeout_marker": timeout_present,
            }
        )

        if not timeout_present:
            add(
                findings,
                "HIGH",
                "TIMEOUT",
                path.relative_to(ROOT),
                "External HTTP/client marker found without obvious timeout=.",
                ", ".join(hits),
            )

    return rows


def scan_retry_patterns(findings):
    rows = []

    for path in APP.rglob("*.py"):
        text = read(path)
        lowered = text.lower()

        retry_markers = [
            marker
            for marker in (
                "retry",
                "max_retries",
                "autoretry",
                "backoff",
                "attempt",
            )
            if marker in lowered
        ]

        while_true = "while True" in text

        if retry_markers or while_true:
            rows.append(
                {
                    "file": str(path.relative_to(ROOT)),
                    "retry_markers": retry_markers,
                    "while_true": while_true,
                }
            )

        if while_true and not any(
            marker in lowered
            for marker in (
                "break",
                "max_",
                "attempt",
                "timeout",
            )
        ):
            add(
                findings,
                "HIGH",
                "RETRY",
                path.relative_to(ROOT),
                "Potential unbounded retry/loop pattern.",
            )

    return rows


def scan_background_jobs(findings):
    rows = []

    job_markers = (
        "@celery",
        "@shared_task",
        "dramatiq.actor",
        "@actor",
        "send_task(",
        ".delay(",
        ".apply_async(",
    )

    for path in APP.rglob("*.py"):
        text = read(path)

        if not any(marker in text for marker in job_markers):
            continue

        retry_present = any(
            marker in text.lower()
            for marker in (
                "retry",
                "max_retries",
                "backoff",
                "attempt",
            )
        )

        error_present = any(
            marker in text.lower()
            for marker in (
                "except",
                "error",
                "failed",
                "failure",
            )
        )

        rows.append(
            {
                "file": str(path.relative_to(ROOT)),
                "retry_marker": retry_present,
                "error_marker": error_present,
            }
        )

        if not retry_present:
            add(
                findings,
                "MEDIUM",
                "BACKGROUND_JOBS",
                path.relative_to(ROOT),
                "Background-job source has no obvious retry marker.",
            )

        if not error_present:
            add(
                findings,
                "MEDIUM",
                "BACKGROUND_JOBS",
                path.relative_to(ROOT),
                "Background-job source has no obvious failure/error handling marker.",
            )

    return rows


def scan_backup_restore_evidence(findings):
    candidates = []

    for path in APP.rglob("*.py"):
        text = read(path)
        lowered = text.lower()

        if any(
            marker in lowered
            for marker in (
                "backup",
                "restore",
                "readiness",
                "recovery",
            )
        ):
            candidates.append(
                {
                    "file": str(path.relative_to(ROOT)),
                    "backup": "backup" in lowered,
                    "restore": "restore" in lowered,
                    "evidence": "evidence" in lowered,
                }
            )

    if not candidates:
        add(
            findings,
            "MEDIUM",
            "BACKUP",
            "backend/app",
            "No application source references backup/restore readiness metadata.",
        )

    return candidates


def scan_maintenance_mode(findings):
    candidates = []

    for path in APP.rglob("*.py"):
        text = read(path)
        lowered = text.lower()

        if "maintenance" in lowered or "degraded" in lowered:
            candidates.append(str(path.relative_to(ROOT)))

    if not candidates:
        add(
            findings,
            "LOW",
            "MAINTENANCE_MODE",
            "backend/app",
            "No obvious maintenance/degraded-mode implementation marker found.",
        )

    return candidates


def summary(findings):
    counts = Counter(item["severity"] for item in findings)

    severity_counts = {
        key: counts.get(key, 0)
        for key in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")
    }

    blocking = severity_counts["CRITICAL"] + severity_counts["HIGH"]

    return {
        "severity_counts": severity_counts,
        "blocking_findings": blocking,
        "status": "BLOCKED" if blocking else "PASS_WITH_REVIEW",
    }


def markdown(report):
    counts = report["summary"]["severity_counts"]

    lines = [
        "# PracROC PR-059 Resilience, Backup & DR Audit",
        "",
        f"Generated: {report['generated_at']}",
        "",
        f"Overall status: **{report['summary']['status']}**",
        "",
        "## Severity Summary",
        "",
        f"- Critical: {counts['CRITICAL']}",
        f"- High: {counts['HIGH']}",
        f"- Medium: {counts['MEDIUM']}",
        f"- Low: {counts['LOW']}",
        f"- Info: {counts['INFO']}",
        "",
        "## Findings",
        "",
    ]

    if not report["findings"]:
        lines.append("No findings detected by this resilience baseline.")
    else:
        for item in report["findings"]:
            lines.extend(
                [
                    f"### {item['severity']} - {item['category']}",
                    "",
                    f"Path: `{item['path']}`",
                    "",
                    item["message"],
                    "",
                ]
            )

            if item.get("evidence"):
                lines.extend(
                    [
                        f"Evidence: `{item['evidence']}`",
                        "",
                    ]
                )

    lines.extend(
        [
            "## Important",
            "",
            "Source-level readiness is not proof of recoverability. A real backup and isolated restore test must be completed and evidenced before production sign-off.",
            "",
        ]
    )

    return "\n".join(lines)


def main():
    findings = []

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runbooks": scan_runbooks(findings),
        "http_timeouts": scan_http_timeouts(findings),
        "retry_patterns": scan_retry_patterns(findings),
        "background_jobs": scan_background_jobs(findings),
        "backup_restore_evidence": scan_backup_restore_evidence(findings),
        "maintenance_mode": scan_maintenance_mode(findings),
    }

    report["findings"] = findings
    report["summary"] = summary(findings)

    OUTPUT.mkdir(parents=True, exist_ok=True)

    json_path = OUTPUT / "pr059-resilience-backup-dr.json"
    md_path = OUTPUT / "pr059-resilience-backup-dr.md"

    json_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )
    md_path.write_text(
        markdown(report),
        encoding="utf-8",
    )

    print(f"Resilience audit JSON: {json_path}")
    print(f"Resilience audit Markdown: {md_path}")
    print(f"Status: {report['summary']['status']}")
    print(f"Severity counts: {report['summary']['severity_counts']}")


if __name__ == "__main__":
    main()
