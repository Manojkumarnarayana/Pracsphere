import { DownloadOutlined, PrinterOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Button, Space } from "antd";

import PageContainer from "../components/layout/PageContainer";
import { DataTable, PageHeader, QueryState, SectionCard } from "../components/ui";
import { bapi, useBiz } from "../lib/biz";
import { csv, money, saveText } from "../lib/format";
import type { Product } from "./Products";

export default function PriceList() {
  const { bid, biz } = useBiz();
  const q = useQuery({ queryKey: ["products", bid, "prices"], queryFn: () => bapi<Product[]>(bid, "/products?enabled=true") });
  const rows = (q.data ?? []).filter((p) => p.item_type !== "charge");
  const cols = [
    { key: "name", label: "Product / service" }, { key: "hsn", label: "HSN/SAC" }, { key: "uom", label: "UOM" },
    { key: "tax_rate", label: "GST %" }, { key: "sell_price", label: "Price" }, { key: "sell_price_incl_tax", label: "Price incl. GST" },
  ];
  return (
    <PageContainer>
      <PageHeader title="Price List" subtitle={`Selling prices of ${biz?.name}, to print or send.`}
                  actions={<Space>
                    <Button icon={<DownloadOutlined />} onClick={() => saveText("price-list.csv", csv(rows as unknown as Record<string, unknown>[], cols))}>CSV</Button>
                    <Button type="primary" icon={<PrinterOutlined />} onClick={() => window.print()}>Print</Button>
                  </Space>} />
      <QueryState query={q} resource="price list">
        <SectionCard flush className="pb-print-area">
          <DataTable size="small" rowKey="id" dataSource={rows} pagination={false}
                 columns={[
                   { title: "Product / service", dataIndex: "name" }, { title: "HSN/SAC", dataIndex: "hsn" }, { title: "UOM", dataIndex: "uom" },
                   { title: "GST", dataIndex: "tax_rate", render: (v) => `${v}%` },
                   { title: "Price", dataIndex: "sell_price", align: "right", render: (v) => money(v) },
                   { title: "Price incl. GST", dataIndex: "sell_price_incl_tax", align: "right", render: (v) => money(v) },
                 ]} />
        </SectionCard>
      </QueryState>
    </PageContainer>
  );
}
