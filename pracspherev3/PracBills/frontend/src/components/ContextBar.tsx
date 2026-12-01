import { DownOutlined, PlusOutlined, SettingOutlined, ShopOutlined } from "@ant-design/icons";
import { Button, Dropdown, Select, Space } from "antd";
import { useNavigate } from "react-router-dom";

import { useBiz } from "../lib/biz";
import DateRangeSelector from "./DateRangeSelector";

export const CREATE_ITEMS: { key: string; label: string }[] = [
  { key: "sale_invoice", label: "Sale Invoice" }, { key: "purchase_invoice", label: "Purchase Invoice" },
  { key: "quotation", label: "Quotation" }, { key: "delivery_challan", label: "Delivery Challan" },
  { key: "proforma", label: "Proforma" }, { key: "purchase_order", label: "Purchase Order" },
  { key: "sale_order", label: "Sale Order" }, { key: "job_work", label: "Job Work" },
  { key: "credit_note", label: "Credit Note" }, { key: "debit_note", label: "Debit Note" },
  { key: "service_request", label: "Service Request" },
];

/** Business switcher, the working period (date range on the Indian F.Y.) and the Create menu, above every page. */
export default function ContextBar() {
  const { businesses, biz, select, fy } = useBiz();
  const navigate = useNavigate();
  if (!biz) return null;
  return (
    <div className="pb-context" role="region" aria-label="Business and date range">
      <Space wrap size={8}>
        <ShopOutlined aria-hidden style={{ color: "var(--pr-text-secondary)" }} />
        <Select aria-label="Business" size="small" value={biz.id} onChange={select} popupMatchSelectWidth={false}
                style={{ minWidth: 220 }} options={businesses.map((b) => ({ value: b.id, label: b.name }))}
                popupRender={(menu) => (
                  <>
                    {menu}
                    <Button type="link" size="small" icon={<PlusOutlined />} onClick={() => navigate("/setup")}>Add business</Button>
                  </>
                )} />
        <span className="pb-muted">{biz.gstin || "GSTIN not set"}</span>
        <span className="pb-muted" title="Financial year the selected date range ends in (document numbering, GST periods)">F.Y. {fy}</span>
      </Space>
      <Space size={8}>
        <Button size="small" icon={<SettingOutlined />} onClick={() => navigate("/settings")}>Settings</Button>
        <Dropdown menu={{ items: CREATE_ITEMS.map((i) => ({ key: i.key, label: i.label })),
                          onClick: ({ key }) => navigate(`/docs/${key}/new`) }}>
          <Button type="primary" size="small" icon={<PlusOutlined />}>Create <DownOutlined /></Button>
        </Dropdown>
      </Space>
      {/* its own row, so Custom Range's From / To / Apply / Reset never push Settings and Create around */}
      <div className="pb-context__period"><DateRangeSelector /></div>
    </div>
  );
}
