import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { EmptyState, QueryState } from "./ui";

/** QueryState (loading / error) plus an empty state, then renders the data. */
export function Loaded<T>({ query, empty, emptyTitle, emptyDescription, children }: {
  query: UseQueryResult<T>;
  empty?: (d: T) => boolean;
  emptyTitle?: ReactNode;
  emptyDescription?: ReactNode;
  children: (d: T) => ReactNode;
}) {
  return (
    <QueryState query={query}>
      {query.data !== undefined && (empty?.(query.data)
        ? <EmptyState compact title={emptyTitle ?? "Nothing here"} description={emptyDescription} />
        : children(query.data))}
    </QueryState>
  );
}
