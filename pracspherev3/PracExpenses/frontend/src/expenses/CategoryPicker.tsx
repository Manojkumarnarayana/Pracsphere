import { TreeSelect } from "antd";
import { useMemo } from "react";

import type { Category } from "./types";

interface Node { value: string; title: string; path: string; search: string; disabled?: boolean; children?: Node[] }

/** The category tree as TreeSelect nodes. `only` keeps a category when it (or one under it) passes; unusable ones are greyed. */
export function categoryTree(cats: Category[], keep?: (c: Category) => boolean, current?: string | null): Node[] {
  const byParent = new Map<string | null, Category[]>();
  for (const c of cats) { const k = c.parent_id && cats.some((x) => x.id === c.parent_id) ? c.parent_id : null; byParent.set(k, [...(byParent.get(k) ?? []), c]); }
  const build = (pid: string | null): Node[] => (byParent.get(pid) ?? []).flatMap((c) => {
    const children = build(c.id);
    const show = c.id === current || ((!keep || keep(c)) && c.usable) || children.length > 0;
    if (!show) return [];
    return [{ value: c.id, title: c.name, path: c.path || c.name, search: `${c.code} ${c.path}`.toLowerCase(),
      disabled: c.id !== current && (!c.usable || (keep ? !keep(c) : false)), children: children.length ? children : undefined }];
  });
  return build(null);
}

/** Pick a category, sub-category or sub-sub-category (Sai, 17-11-2026). Type to search by name, parent or reference. */
export default function CategoryPicker({ cats, value, onChange, disabled, size, style, placeholder = "Select", status, allowClear }: {
  cats: Category[]; value: string | null | undefined; onChange: (id: string) => void; disabled?: boolean; size?: "small" | "middle";
  style?: React.CSSProperties; placeholder?: string; status?: "error"; allowClear?: boolean;
}) {
  const data = useMemo(() => categoryTree(cats, undefined, value), [cats, value]);
  return (
    <TreeSelect<string> disabled={disabled} size={size} style={{ width: "100%", ...style }} value={value || undefined} placeholder={placeholder} status={status}
      allowClear={allowClear} showSearch treeData={data} treeNodeLabelProp="path" treeDefaultExpandAll={false} popupMatchSelectWidth={false}
      filterTreeNode={(input, node) => String((node as unknown as Node).search).includes(input.trim().toLowerCase())}
      onChange={(v) => onChange(v ?? "")} styles={{ popup: { root: { maxHeight: 420, overflow: "auto", minWidth: 320 } } }} />
  );
}
