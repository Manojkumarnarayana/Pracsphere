import type { ReactNode } from "react";

import { Link } from "react-router-dom";

import type { Tone } from "../../app/theme";


type StatCardProps = {
    label: string;
    value: ReactNode;
    /** Outline icon (antd or lucide), shown in a tinted circle on the right. */
    icon?: ReactNode;
    /** Meaning of the metric: counts blue, healthy green, in-flight orange, problems red. */
    tone?: Tone;
    /** Caption under the value ("of 32 open", "last 7 days"). */
    hint?: ReactNode;
    /** Makes the whole card a link to the filtered list behind the number. */
    to?: string;
};


/**
 * Tone for a "problem" count: the given tone while the count is above zero,
 * slate when it is zero or not a number (DESIGN.md: slate when a problem
 * count is zero).
 */
export function countTone(
    value: unknown,
    tone: Tone,
): Tone {
    return Number(value) > 0 ? tone : "slate";
}


const indianNumber = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });


/** Numbers get Indian digit grouping (1,00,000); anything else renders as given. */
export function formatStatValue(value: ReactNode): ReactNode {
    return typeof value === "number" && Number.isFinite(value)
        ? indianNumber.format(value)
        : value;
}


/** Tinted KPI tile for the summary row at the top of dashboards and list pages. */
export default function StatCard({
    label,
    value,
    icon,
    tone = "slate",
    hint,
    to,
}: StatCardProps) {
    const content = (
        <>
            <div className="min-w-0">
                <div className="pr-stat__label">{label}</div>
                <div className="pr-stat__value">{formatStatValue(value)}</div>
                {hint && <div className="pr-stat__hint">{hint}</div>}
            </div>

            {
                icon
                && (
                    <span
                        className="pr-stat__icon"
                        aria-hidden
                    >
                        {icon}
                    </span>
                )
            }
        </>
    );

    const className = `pr-stat pr-tone-${tone}`;

    if (to) {
        return (
            <Link
                to={to}
                className={className}
            >
                {content}
            </Link>
        );
    }

    return <div className={className}>{content}</div>;
}


/** Responsive row of stat cards (wraps on its own). */
export function StatGrid({
    children,
    minWidth = 190,
}: {
    children: ReactNode;
    minWidth?: number;
}) {
    return (
        <div
            className="pr-stat-grid"
            style={{
                gridTemplateColumns: `repeat(auto-fit, minmax(${minWidth}px, 1fr))`,
            }}
        >
            {children}
        </div>
    );
}
