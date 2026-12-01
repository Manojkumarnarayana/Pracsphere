from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
OUTPUT = ROOT / "docs" / "audits"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


REQUIRED_AUDITS = [
    "pr052-enterprise-audit.json",
    "pr053-integration-e2e.json",
    "pr054-api-contract-validation.json",
    "pr055-database-integrity.json",
    "pr056-security-auth-hardening.json",
    "pr057-performance-query-hardening.json",
    "pr058-frontend-ux-accessibility.json",
    "pr059-resilience-backup-dr.json",
]


SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")
BLOCKING_SEVERITIES = {"CRITICAL", "HIGH"}


def invalid_report(reason):
    # The gate fails closed: a report that cannot be trusted counts as CRITICAL.
    return {
        "summary": {
            "status": "INVALID",
            "severity_counts": {
                "CRITICAL": 1,
                "HIGH": 0,
                "MEDIUM": 0,
                "LOW": 0,
                "INFO": 0,
            },
        },
        "findings": [
            {
                "severity": "CRITICAL",
                "category": "REPORT_PARSE",
                "message": reason,
            }
        ],
    }


def load_prior_reports():
    reports = []
    missing = []

    for name in REQUIRED_AUDITS:
        path = OUTPUT / name

        if not path.exists():
            missing.append(name)
            continue

        try:
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            payload = invalid_report(f"Could not parse report: {exc}")

        if not isinstance(payload, dict):
            payload = invalid_report("Report is not a JSON object.")
        elif not isinstance(payload.get("findings"), list):
            payload = invalid_report("Report has no findings list.")

        reports.append(
            {
                "name": name,
                "path": str(path.relative_to(ROOT)),
                "payload": payload,
            }
        )

    return reports, missing


def aggregate_findings(reports):
    counts = Counter()
    findings = []

    for report in reports:
        payload = report["payload"]
        source = report["name"]
        listed = Counter()

        for item in payload["findings"]:
            if not isinstance(item, dict):
                item = {
                    "severity": "CRITICAL",
                    "category": "REPORT_PARSE",
                    "message": "Finding entry is not a JSON object.",
                }

            # Normalise case, and treat a missing or unrecognised severity as
            # blocking rather than letting it slip through as INFO.
            raw_severity = str(item.get("severity") or "").strip().upper()
            severity = raw_severity if raw_severity in SEVERITIES else "HIGH"
            listed[severity] += 1

            if severity in BLOCKING_SEVERITIES:
                findings.append(
                    {
                        "source": source,
                        "severity": severity,
                        "category": item.get("category"),
                        "path": item.get("path"),
                        "message": item.get("message"),
                        "evidence": item.get("evidence"),
                    }
                )

        # A report whose own summary claims more blockers than its findings list
        # shows (for example a truncated list) must not lower the gate.
        summary = payload.get("summary")
        summary_counts = summary.get("severity_counts") if isinstance(summary, dict) else None
        if not isinstance(summary_counts, dict):
            summary_counts = {}

        for severity in SEVERITIES:
            reported = summary_counts.get(severity, 0)
            if not isinstance(reported, int) or isinstance(reported, bool):
                reported = 0

            if severity in BLOCKING_SEVERITIES and reported > listed[severity]:
                findings.append(
                    {
                        "source": source,
                        "severity": severity,
                        "category": "REPORT_SUMMARY_MISMATCH",
                        "path": report["path"],
                        "message": (
                            f"Report summary counts {reported} {severity} finding(s) "
                            f"but only {listed[severity]} are listed."
                        ),
                        "evidence": None,
                    }
                )
                listed[severity] = reported

            counts[severity] += listed[severity]

    severity_counts = {key: counts.get(key, 0) for key in SEVERITIES}

    return severity_counts, findings


def runtime_checks():
    checks = []

    try:
        from app.main import app
        schema = app.openapi()
        checks.append(
            {
                "name": "OpenAPI generation",
                "status": "PASS" if schema.get("paths") else "FAIL",
                "detail": f"paths={len(schema.get('paths', {}))}",
            }
        )
    except Exception as exc:
        checks.append(
            {
                "name": "OpenAPI generation",
                "status": "FAIL",
                "detail": str(exc),
            }
        )

    migration = (
        BACKEND
        / "migrations"
        / "versions"
        / "0051_release_acceptance.py"
    )

    if migration.exists():
        text = migration.read_text(encoding="utf-8-sig")

        ok = (
            'revision = "0051_release_acceptance"' in text
            and 'down_revision = "0050_prod_readiness"' in text
        )

        checks.append(
            {
                "name": "Latest migration chain",
                "status": "PASS" if ok else "FAIL",
                "detail": "0051_release_acceptance -> 0050_prod_readiness",
            }
        )
    else:
        checks.append(
            {
                "name": "Latest migration chain",
                "status": "FAIL",
                "detail": "0051_release_acceptance.py missing",
            }
        )

    for name in [
        "production_readiness_assessment.py",
        "release_acceptance.py",
    ]:
        path = BACKEND / "app" / "models" / name
        checks.append(
            {
                "name": f"Model present: {name}",
                "status": "PASS" if path.exists() else "FAIL",
                "detail": str(path.relative_to(ROOT)),
            }
        )

    return checks


def determine_status(missing, severity_counts, checks):
    if missing:
        return "INCOMPLETE"

    if severity_counts["CRITICAL"] or severity_counts["HIGH"]:
        return "BLOCKED"

    if any(item["status"] != "PASS" for item in checks):
        return "BLOCKED"

    return "READY_FOR_SIGNOFF"


def inline(value):
    # Report fields come from other audit files; keep them on one line and out of
    # code-span/heading syntax so they cannot restructure the gate report.
    return " ".join(str(value).replace("`", "'").split())


def markdown(report):
    counts = report["severity_counts"]

    lines = [
        "# PracROC PR-060 Final Release Gate",
        "",
        f"Generated: {report['generated_at']}",
        "",
        f"Final gate status: **{report['status']}**",
        "",
        "## Aggregated Severity Counts",
        "",
        f"- Critical: {counts['CRITICAL']}",
        f"- High: {counts['HIGH']}",
        f"- Medium: {counts['MEDIUM']}",
        f"- Low: {counts['LOW']}",
        f"- Info: {counts['INFO']}",
        "",
        "## Required Audit Reports",
        "",
    ]

    for audit in REQUIRED_AUDITS:
        present = audit not in report["missing_reports"]
        lines.append(
            f"- {'PASS' if present else 'MISSING'} - {audit}"
        )

    lines.extend(
        [
            "",
            "## Runtime/Repository Gates",
            "",
        ]
    )

    for check in report["runtime_checks"]:
        lines.append(
            f"- {check['status']} - {check['name']}: {check['detail']}"
        )

    lines.extend(
        [
            "",
            "## Blocking Findings",
            "",
        ]
    )

    if not report["blocking_findings"]:
        lines.append("No aggregated HIGH/CRITICAL findings were reported.")
    else:
        for item in report["blocking_findings"]:
            lines.extend(
                [
                    f"### {item['severity']} - {inline(item.get('category'))}",
                    "",
                    f"Source: `{item['source']}`",
                    "",
                    inline(item.get("message") or ""),
                    "",
                ]
            )

            if item.get("path"):
                lines.append(f"Path: `{inline(item['path'])}`")
                lines.append("")

            if item.get("evidence"):
                lines.append(f"Evidence: `{inline(item['evidence'])}`")
                lines.append("")

    lines.extend(
        [
            "## Decision Rule",
            "",
            "- READY_FOR_SIGNOFF means automated repository gates found no HIGH/CRITICAL blockers.",
            "- BLOCKED means at least one HIGH/CRITICAL or runtime/repository gate failed.",
            "- INCOMPLETE means one or more required audit reports are missing.",
            "",
            "A READY_FOR_SIGNOFF status is not equivalent to production approval. Human review, UAT acceptance, backup/restore evidence, and operational sign-off are still required.",
            "",
        ]
    )

    return "\n".join(lines)


def main():
    reports, missing = load_prior_reports()
    severity_counts, blocking_findings = aggregate_findings(reports)
    checks = runtime_checks()
    status = determine_status(missing, severity_counts, checks)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "required_reports": REQUIRED_AUDITS,
        "missing_reports": missing,
        "severity_counts": severity_counts,
        "blocking_findings": blocking_findings,
        "runtime_checks": checks,
    }

    OUTPUT.mkdir(parents=True, exist_ok=True)

    json_path = OUTPUT / "pr060-final-release-gate.json"
    md_path = OUTPUT / "pr060-final-release-gate.md"

    json_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    md_path.write_text(
        markdown(report),
        encoding="utf-8",
    )

    print(f"Final gate JSON: {json_path}")
    print(f"Final gate Markdown: {md_path}")
    print(f"Final gate status: {status}")
    print(f"Severity counts: {severity_counts}")


if __name__ == "__main__":
    main()
