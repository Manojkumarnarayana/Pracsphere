import { PlusOutlined, UserOutlined } from "@ant-design/icons";
import { App, Button, Form, Input, Modal, Select, Space, Spin, Typography } from "antd";
import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { PartyAttrs } from "../api/types";
import { errorText } from "./common";

const TYPES = [
  ["individual", "Individual"], ["huf", "HUF"], ["sole_proprietorship", "Sole proprietorship"], ["partnership_firm", "Partnership firm"],
  ["llp", "LLP"], ["company", "Company"], ["trust", "Trust"], ["society", "Society"], ["cooperative_society", "Co-operative society"],
  ["aop", "AOP"], ["boi", "BOI"], ["government_body", "Government body"], ["local_authority", "Local authority"],
].map(([value, label]) => ({ value, label }));

/** PracHub sub-types (PracHub party_rules.ENTITY_TYPES); a sub-type is mandatory for firms and companies. */
const SUB_TYPES: Record<string, string[]> = {
  individual: ["resident", "nri", "foreign_national", "minor"],
  partnership_firm: ["registered", "unregistered"],
  llp: ["indian", "foreign"],
  company: ["private_limited", "public_unlisted", "public_listed", "opc", "section_8", "nidhi", "producer", "government", "foreign_company", "unlimited"],
  trust: ["public_charitable", "private", "religious"],
  government_body: ["central", "state", "psu_department"],
  local_authority: ["municipal", "panchayat", "other"],
};
const SUB_REQUIRED = new Set(["partnership_firm", "company"]);
const SUB_LABEL: Record<string, string> = { nri: "NRI", opc: "OPC", section_8: "Section 8", psu_department: "PSU / department" };
const subLabel = (s: string) => SUB_LABEL[s] || s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, " ");
const DEFAULT_ID: Record<string, string> = { company: "CIN", llp: "LLPIN" };

export const partyLine = (p: PartyAttrs) =>
  [p.type?.replace(/_/g, " "), p.primary_identifier || p.pan, p.address || p.registered_office].filter(Boolean).join(" · ");

/** Searches the PracHub party master (through this app's API). Creating a party creates it in PracHub. */
export default function PartyPicker({ value, onChange, allowedTypes, placeholder }: {
  value: PartyAttrs | null; onChange: (p: PartyAttrs | null) => void; allowedTypes?: string[]; placeholder?: string;
}) {
  const { message } = App.useApp();
  const [opts, setOpts] = useState<PartyAttrs[]>([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [form] = Form.useForm();
  const entityType: string | undefined = Form.useWatch("entity_type", form);
  const subTypes = (entityType && SUB_TYPES[entityType]) || [];
  const timer = useRef<number>(undefined);

  const search = (q: string) => {
    window.clearTimeout(timer.current);
    if (!q.trim()) return;
    timer.current = window.setTimeout(async () => {
      setLoading(true);
      setErr(null);
      try {
        const type = allowedTypes?.length === 1 ? `&entity_type=${allowedTypes[0]}` : "";
        const r = await api<{ items: PartyAttrs[] }>(`/parties/search?q=${encodeURIComponent(q)}${type}`);
        setOpts(r.items.filter((p) => !allowedTypes?.length || allowedTypes.includes(p.type)));
      } catch (e) {
        setErr(errorText(e));
        setOpts([]);
      } finally {
        setLoading(false);
      }
    }, 300);
  };
  useEffect(() => () => window.clearTimeout(timer.current), []);

  const create = async () => {
    const v = await form.validateFields();
    try {
      const identifiers = v.identifier ? [{ type: v.identifier_type, value: String(v.identifier).toUpperCase() }] : [];
      const addresses = v.address ? [{ kind: v.entity_type === "individual" ? "residential" : "registered_office", line1: v.address, country: "IN", is_primary: true }] : [];
      const p = await api<PartyAttrs>("/parties", { method: "POST", body: { entity_type: v.entity_type, sub_type: v.sub_type || undefined, display_name: v.name, identifiers, addresses } });
      onChange(p);
      setCreating(false);
      form.resetFields();
      message.success("Party created in PracHub");
    } catch (e) {
      message.error(errorText(e));
    }
  };

  return (
    <>
      <Space.Compact style={{ width: "100%" }}>
        <Select showSearch allowClear filterOption={false} style={{ flex: 1, minWidth: 0 }} placeholder={placeholder || "Search parties by name, PAN, CIN…"}
          value={value?.party_id} onSearch={search} onClear={() => onChange(null)}
          notFoundContent={loading ? <Spin size="small" /> : err ? <Typography.Text type="danger">{err}</Typography.Text> : "Type to search PracHub"}
          onChange={(id) => onChange(opts.find((o) => o.party_id === id) || null)}
          options={(value && !opts.some((o) => o.party_id === value.party_id) ? [value, ...opts] : opts).map((p) => ({
            value: p.party_id,
            label: <span><UserOutlined /> {p.name} <Typography.Text type="secondary" style={{ fontSize: 12 }}>{partyLine(p)}</Typography.Text></span>,
          }))} />
        <Button icon={<PlusOutlined />} onClick={() => setCreating(true)}>New</Button>
      </Space.Compact>
      <Modal title="New party in PracHub" open={creating} onOk={create} onCancel={() => setCreating(false)} okText="Create" destroyOnHidden>
        <Form form={form} layout="vertical"
          initialValues={{ entity_type: allowedTypes?.[0] || "individual", identifier_type: DEFAULT_ID[allowedTypes?.[0] || ""] || "PAN" }}
          onValuesChange={(ch) => { if ("entity_type" in ch) form.setFieldsValue({ sub_type: undefined, identifier_type: DEFAULT_ID[ch.entity_type] || "PAN" }); }}>
          <Form.Item name="entity_type" label="Type" rules={[{ required: true }]}>
            <Select options={allowedTypes?.length ? TYPES.filter((t) => allowedTypes.includes(t.value)) : TYPES} />
          </Form.Item>
          {subTypes.length > 0 && (
            <Form.Item name="sub_type" label="Sub-type" rules={[{ required: SUB_REQUIRED.has(entityType || ""), message: "Choose the sub-type" }]}>
              <Select allowClear placeholder="Select" options={subTypes.map((x) => ({ value: x, label: subLabel(x) }))} />
            </Form.Item>
          )}
          <Form.Item name="name" label="Name" rules={[{ required: true, max: 200 }]}><Input /></Form.Item>
          <Space.Compact style={{ width: "100%" }}>
            <Form.Item name="identifier_type" noStyle><Select style={{ width: 110 }} options={["PAN", "CIN", "LLPIN", "GSTIN"].map((x) => ({ value: x, label: x }))} /></Form.Item>
            <Form.Item name="identifier" noStyle><Input placeholder="Identifier (optional)" /></Form.Item>
          </Space.Compact>
          <Form.Item name="address" label="Address" style={{ marginTop: 16 }}><Input.TextArea autoSize={{ minRows: 2 }} /></Form.Item>
        </Form>
      </Modal>
    </>
  );
}
