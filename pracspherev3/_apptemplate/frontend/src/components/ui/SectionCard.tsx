import type { CSSProperties, ReactNode } from "react";


type SectionCardProps = {
    title?: ReactNode;
    /** Right side of the header: a "View all" link, a refresh button or small controls. */
    extra?: ReactNode;
    /** Remove body padding so a table runs edge to edge. */
    flush?: boolean;
    className?: string;
    style?: CSSProperties;
    children: ReactNode;
};


/**
 * White bordered panel with an optional title row (`pr-card`). Use for
 * page sections; antd `Card` remains fine inside forms and grids that
 * already use it, with the theme applying the same radius and border.
 */
export default function SectionCard({
    title,
    extra,
    flush,
    className,
    style,
    children,
}: SectionCardProps) {
    return (
        <section
            className={`pr-card${className ? ` ${className}` : ""}`}
            style={style}
        >
            {
                (title || extra)
                && (
                    <div className="pr-card__header">
                        {title ? <h2 className="pr-card__title">{title}</h2> : <span />}
                        {extra}
                    </div>
                )
            }

            <div className={`pr-card__body${flush ? " pr-card__body--flush" : ""}`}>
                {children}
            </div>
        </section>
    );
}
