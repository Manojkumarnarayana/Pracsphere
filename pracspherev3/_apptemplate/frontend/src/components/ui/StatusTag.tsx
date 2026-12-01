import type { ReactNode } from "react";

import type { Tone } from "../../app/theme";


/*
 * PracSphere status -> tone mapping (DESIGN.md section 3.2). Same table
 * as pracROC's StatusTag plus the ITSM states PracSupport uses. Keys are
 * normalised: upper case, spaces and hyphens become underscores.
 *
 *   green   done, valid, healthy
 *   orange  in progress / waiting / due soon / needs review
 *   blue    new, pending, scheduled, informational
 *   red     overdue, failed, breached, blocked, rejected
 *   purple  critical
 *   slate   draft, not started, closed, cancelled, archived
 *
 * A new status takes the tone of its nearest meaning; do not add a tone.
 */
const STATUS_TONES: Record<string, Tone> = {
    // green
    ACTIVE: "green",
    APPROVED: "green",
    AUTHORIZED: "green",
    COMPLETED: "green",
    COMPLETE: "green",
    DONE: "green",
    RESOLVED: "green",
    FULFILLED: "green",
    DEPLOYED: "green",
    MERGED: "green",
    PASSED: "green",
    SUCCESS: "green",
    SUCCEEDED: "green",
    HEALTHY: "green",
    OPERATIONAL: "green",
    ON_TRACK: "green",
    MET: "green",
    VERIFIED: "green",
    VALID: "green",
    PUBLISHED: "green",
    RELEASED: "green",
    CONNECTED: "green",
    ACCEPTED: "green",
    READY: "green",
    UP: "green",
    LOW: "green",
    FIX_DEPLOYED: "green",
    IMPLEMENTED: "green",
    RECOVERED: "green",

    // blue
    NEW: "blue",
    OPEN: "blue",
    PENDING: "blue",
    QUEUED: "blue",
    SUBMITTED: "blue",
    ASSIGNED: "blue",
    SCHEDULED: "blue",
    PLANNED: "blue",
    UPCOMING: "blue",
    TODO: "blue",
    TO_DO: "blue",
    BACKLOG: "blue",
    INFO: "blue",
    INFORMATIONAL: "blue",
    SENT: "blue",
    ACKNOWLEDGED: "blue",
    RUNNING: "blue",
    PROPOSED: "blue",
    REQUESTED: "blue",
    LOGGED: "blue",
    DETECTED: "blue",
    DECLARED: "blue",
    FIX_PLANNED: "blue",
    FIX_IDENTIFIED: "blue",
    MAINTENANCE: "blue",

    // orange
    IN_PROGRESS: "orange",
    WORK_IN_PROGRESS: "orange",
    ON_HOLD: "orange",
    WAITING: "orange",
    WAITING_ON_USER: "orange",
    WAITING_ON_CUSTOMER: "orange",
    AWAITING_CUSTOMER: "orange",
    AWAITING_THIRD_PARTY: "orange",
    AWAITING_APPROVAL: "orange",
    AWAITING_REVIEW: "orange",
    PENDING_APPROVAL: "orange",
    IN_REVIEW: "orange",
    UNDER_REVIEW: "orange",
    REVIEW: "orange",
    IN_QA: "orange",
    IN_UAT: "orange",
    INVESTIGATING: "orange",
    IDENTIFIED: "orange",
    MONITORING: "orange",
    AT_RISK: "orange",
    SLA_AT_RISK: "orange",
    DUE_SOON: "orange",
    WARNING: "orange",
    DEGRADED: "orange",
    PARTIAL: "orange",
    PARTIAL_OUTAGE: "orange",
    CHANGES_REQUESTED: "orange",
    REOPENED: "orange",
    MEDIUM: "orange",
    MODERATE: "orange",
    WAITING_ON_THIRD_PARTY: "orange",
    WAITING_ON_APPROVAL: "orange",
    WAITING_FOR_CUSTOMER: "orange",
    AWAITING_INFO: "orange",
    PENDING_CUSTOMER: "orange",
    IMPLEMENTING: "orange",
    ASSESSMENT: "orange",
    AUTHORIZATION: "orange",
    IN_IMPLEMENTATION: "orange",
    ROOT_CAUSE_ANALYSIS: "orange",
    WORKAROUND: "orange",
    WORKAROUND_AVAILABLE: "orange",
    KNOWN_ERROR: "orange",
    MITIGATED: "orange",
    RECOVERING: "orange",
    ROLLING_BACK: "orange",
    CUSTOMER_RESPONDED: "orange",
    UNDER_INVESTIGATION: "orange",
    ROOT_CAUSE_IDENTIFIED: "orange",
    MITIGATING: "orange",
    POST_INCIDENT_REVIEW: "orange",
    CHANGE_REQUESTED: "orange",

    // red
    OVERDUE: "red",
    BREACHED: "red",
    SLA_BREACHED: "red",
    FAILED: "red",
    FAILURE: "red",
    ERROR: "red",
    REJECTED: "red",
    BLOCKED: "red",
    EXPIRED: "red",
    INACTIVE: "red",
    DOWN: "red",
    OUTAGE: "red",
    MAJOR_OUTAGE: "red",
    UNHEALTHY: "red",
    ESCALATED: "red",
    HIGH: "red",
    QA_FAILED: "red",
    ROLLED_BACK: "red",
    CRITICAL_UNASSIGNED: "red",

    // purple
    CRITICAL: "purple",
    MAJOR: "purple",

    // slate
    DRAFT: "slate",
    NOT_STARTED: "slate",
    CLOSED: "slate",
    CANCELLED: "slate",
    CANCELED: "slate",
    ARCHIVED: "slate",
    RETIRED: "slate",
    DISABLED: "slate",
    PAUSED: "slate",
    WITHDRAWN: "slate",
    DUPLICATE: "slate",
    NOT_APPLICABLE: "slate",
    UNKNOWN: "slate",
    INACTIVE_DRAFT: "slate",
    SUPERSEDED: "slate",
    DEPRECATED: "slate",
    CANCELED_BY_USER: "slate",
};


/*
 * Record category (request / ticket type) tones. Change requests are teal
 * (Sai, 2026-10-30); purple stays reserved for critical severity and AI.
 */
const CATEGORY_TONES: Record<string, Tone> = {
    INCIDENT: "blue",
    SERVICE_REQUEST: "teal",
    BUG: "red",
    CHANGE: "teal",
    CHANGE_REQUEST: "teal",
};


export function normaliseStatus(
    status: string | null | undefined,
): string {
    return (status ?? "")
        .trim()
        .toUpperCase()
        .replace(/[\s-]+/g, "_");
}


/** Tone for a raw status code; unknown statuses are slate. */
export function statusTone(
    status: string | null | undefined,
): Tone {
    return STATUS_TONES[normaliseStatus(status)] ?? "slate";
}


/** Tone for a record category such as `change`; unknown categories are slate. */
export function categoryTone(
    category: string | null | undefined,
): Tone {
    return CATEGORY_TONES[normaliseStatus(category)] ?? "slate";
}


/** `in_progress` -> `In Progress`. */
export function humanizeStatus(
    status: string | null | undefined,
): string {
    if (!status) {
        return "-";
    }

    return status
        .replace(/[_-]+/g, " ")
        .trim()
        .replace(/\b\w/g, (character) => character.toUpperCase());
}


type StatusTagProps = {
    /** Raw status code from the API; humanised for display unless children are given. */
    status?: string | null;
    /** Overrides the tone inferred from the status. */
    tone?: Tone;
    /** Leading dot, as in detail-header chips. */
    dot?: boolean;
    /** White background with a border, for neutral states. */
    outline?: boolean;
    /** Accessible description when the visible text is terse (e.g. "P1"). */
    title?: string;
    /** Leading icon (e.g. a request-type glyph). */
    icon?: ReactNode;
    /** Extra classes (spacing, `capitalize`). */
    className?: string;
    /** Test hook. */
    "data-testid"?: string;
    children?: ReactNode;
};


/**
 * Soft coloured status chip. Always carries text: colour supports the
 * label and never replaces it.
 */
export default function StatusTag({
    status,
    tone,
    dot,
    outline,
    title,
    "data-testid": testId,
    icon,
    className,
    children,
}: StatusTagProps) {
    const resolved = tone ?? statusTone(status);

    const classes = [
        "pr-tag",
        `pr-tag--${resolved}`,
        dot ? "pr-tag--dot" : "",
        outline ? "pr-tag--outline" : "",
        className ?? "",
    ]
        .filter(Boolean)
        .join(" ");

    return (
        <span
            className={classes}
            title={title}
            data-testid={testId}
            data-tone={resolved}
        >
            {icon}
            {children ?? humanizeStatus(status)}
        </span>
    );
}


/*
 * Priority (P1-P4, from the backend impact x urgency matrix). Follows the
 * suite severity scale: Critical purple, High red, Medium orange, Low green.
 */
export const priorityNames: Record<number, string> = {
    1: "Critical",
    2: "High",
    3: "Medium",
    4: "Low",
};


/*
 * Named priority levels (work items, problems, changes, catalog) on the
 * same scale: critical/highest/urgent purple, high red, medium orange,
 * low/lowest green.
 */
const PRIORITY_LEVEL_TONES: Record<string, Tone> = {
    CRITICAL: "purple",
    HIGHEST: "purple",
    URGENT: "purple",
    P1: "purple",
    HIGH: "red",
    P2: "red",
    MEDIUM: "orange",
    MODERATE: "orange",
    NORMAL: "orange",
    P3: "orange",
    LOW: "green",
    LOWEST: "green",
    MINOR: "green",
    PLANNING: "green",
    P4: "green",
};


export function priorityTone(
    priority: number | string | null | undefined,
): Tone {
    if (typeof priority === "string") {
        const key = normaliseStatus(priority);
        const numeric = Number(key);

        if (Number.isInteger(numeric) && key !== "") {
            return priorityTone(numeric);
        }

        return PRIORITY_LEVEL_TONES[key] ?? "slate";
    }

    switch (priority) {
        case 1:
            return "purple";
        case 2:
            return "red";
        case 3:
            return "orange";
        case 4:
            return "green";
        default:
            return "slate";
    }
}


/**
 * Priority chip. Shows `P1` by default (the compact form agents scan
 * for); `verbose` shows `P1 Critical`. The name is always in the tooltip
 * and accessible name.
 */
export function PriorityTag({
    priority,
    verbose = false,
}: {
    priority: number | null | undefined;
    verbose?: boolean;
}) {
    if (priority == null) {
        return <StatusTag tone="slate">-</StatusTag>;
    }

    const name = priorityNames[priority] ?? "Unrated";

    return (
        <StatusTag
            tone={priorityTone(priority)}
            title={`Priority ${priority} - ${name}`}
        >
            {verbose ? `P${priority} ${name}` : `P${priority}`}
        </StatusTag>
    );
}
