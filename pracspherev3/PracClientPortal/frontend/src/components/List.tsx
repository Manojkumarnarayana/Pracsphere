import { Empty, Spin, theme } from "antd";
import { CSSProperties, Fragment, Key, ReactNode } from "react";

/**
 * Plain list with the subset of the old antd `List` API this app used (antd 6.6 deprecates `List`; its replacement
 * `Listy` is a virtual list for very long data, which these short lists do not need).
 */
interface ListProps<T> {
  dataSource?: T[];
  renderItem: (item: T, index: number) => ReactNode;
  rowKey?: (item: T, index: number) => Key;
  loading?: boolean;
  locale?: { emptyText?: ReactNode };
  size?: "small" | "default" | "large";
  header?: ReactNode;
  footer?: ReactNode;
  style?: CSSProperties;
  split?: boolean;
}

function List<T>({ dataSource, renderItem, rowKey, loading, locale, size = "default", header, footer, style, split = true }: ListProps<T>) {
  const { token } = theme.useToken();
  const pad = size === "small" ? "8px 0" : size === "large" ? "16px 0" : "12px 0";
  const items = dataSource || [];
  return (
    <Spin spinning={!!loading}>
      <div style={style} role="list">
        {header && <div style={{ padding: pad, borderBottom: `1px solid ${token.colorSplit}` }}>{header}</div>}
        {!items.length && !loading && <div style={{ padding: 16 }}>{locale?.emptyText ?? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} />}</div>}
        {items.map((it, i) => (
          <div key={rowKey ? rowKey(it, i) : i} role="listitem"
            style={{ padding: pad, borderBottom: split && i < items.length - 1 ? `1px solid ${token.colorSplit}` : undefined }}>
            {renderItem(it, i)}
          </div>
        ))}
        {footer && <div style={{ padding: pad }}>{footer}</div>}
      </div>
    </Spin>
  );
}

function Item({ children, actions, extra, onClick, style }: { children?: ReactNode; actions?: ReactNode[]; extra?: ReactNode; onClick?: () => void; style?: CSSProperties }) {
  const { token } = theme.useToken();
  return (
    <div onClick={onClick} style={{ display: "flex", alignItems: "center", gap: 12, cursor: onClick ? "pointer" : undefined, ...style }}>
      <div style={{ flex: 1, minWidth: 0 }}>{children}</div>
      {!!actions?.length && (
        <div style={{ display: "flex", alignItems: "center", flexShrink: 0, color: token.colorTextSecondary }}>
          {actions.map((a, i) => <Fragment key={i}>{i > 0 && <span style={{ width: 1, height: 14, background: token.colorSplit, margin: "0 8px" }} />}{a}</Fragment>)}
        </div>
      )}
      {extra && <div style={{ flexShrink: 0 }}>{extra}</div>}
    </div>
  );
}

function Meta({ title, description, avatar }: { title?: ReactNode; description?: ReactNode; avatar?: ReactNode }) {
  const { token } = theme.useToken();
  return (
    <div style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
      {avatar && <div style={{ flexShrink: 0 }}>{avatar}</div>}
      <div style={{ minWidth: 0 }}>
        {title && <div style={{ color: token.colorText, fontWeight: 500 }}>{title}</div>}
        {description && <div style={{ color: token.colorTextSecondary, fontSize: token.fontSizeSM + 1 }}>{description}</div>}
      </div>
    </div>
  );
}

Item.Meta = Meta;
List.Item = Item;
export default List;
