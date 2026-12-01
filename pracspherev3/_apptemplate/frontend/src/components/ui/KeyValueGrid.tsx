import type { ReactNode } from "react";


export type KeyValueItem = {
    label: string;
    value: ReactNode;
};


/** Muted label above its value, in a wrapping grid. For record summaries and info rails. */
export default function KeyValueGrid({
    items,
    minColumnWidth = 200,
}: {
    items: KeyValueItem[];
    minColumnWidth?: number;
}) {
    return (
        <dl
            className="pr-kv"
            style={{
                gridTemplateColumns: `repeat(auto-fill, minmax(${minColumnWidth}px, 1fr))`,
            }}
        >
            {
                items.map(
                    (item) => (
                        <div key={item.label}>
                            <dt className="pr-kv__label">{item.label}</dt>
                            <dd className="pr-kv__value">
                                {item.value ?? "-"}
                            </dd>
                        </div>
                    ),
                )
            }
        </dl>
    );
}
