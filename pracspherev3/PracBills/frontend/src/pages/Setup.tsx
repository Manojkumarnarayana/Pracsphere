import { ShopOutlined } from "@ant-design/icons";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { App, Button, Col, DatePicker, Form, Input, Row, Select } from "antd";
import dayjs from "dayjs";
import { Navigate, Outlet, useNavigate } from "react-router-dom";

import { api } from "../api/client";
import PageContainer from "../components/layout/PageContainer";
import { EmptyState, ErrorState, LoadingState, PageHeader, SectionCard, FormJson } from "../components/ui";
import { useAuth, atLeast } from "../auth";
import { useBiz, type Business } from "../lib/biz";
import { validGstin } from "../lib/gst";

const CIN_RE = /^[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}$/;
const LLPIN_RE = /^[A-Z]{3}-\d{4}$/;
const TAN_RE = /^[A-Z]{4}\d{5}[A-Z]$/;
/** The constitution a CIN's type code tells (PTC private, PLC public, OPC, NPL section 8); an LLPIN means an LLP. */
function constitutionOf(cin: string): string | undefined {
  if (LLPIN_RE.test(cin)) return "llp";
  if (!CIN_RE.test(cin)) return undefined;
  return ({ PTC: "private_limited", PLC: "public_limited", OPC: "opc", NPL: "section8" } as Record<string, string>)[cin.slice(12, 15)];
}

/** Pages below need a business; with none yet, managers are sent to create one. */
export function RequireBusiness() {
  const { biz, loading, error, refetch } = useBiz();
  const { user } = useAuth();
  if (loading) return <PageContainer><LoadingState /></PageContainer>;
  if (error) return <PageContainer><SectionCard><ErrorState resource="businesses" onRetry={refetch} /></SectionCard></PageContainer>;
  if (!biz) {
    if (atLeast(user, "manager")) return <Navigate to="/setup" replace />;
    return (
      <PageContainer width="form">
        <SectionCard><EmptyState icon={<ShopOutlined />} title="No business yet"
                                 description="Ask a manager to add the first business in PracBills." /></SectionCard>
      </PageContainer>
    );
  }
  return <Outlet />;
}

/** Name, legal identity and contact: Settings > Business profile. */
export function ProfileFields() {
  const { meta } = useBiz();
  const form = Form.useFormInstance();
  return (
    <Row gutter={12}>
      <Col xs={24} md={12}><Form.Item name="name" label="Business name" rules={[{ required: true, message: "Enter the business name" }]}><Input /></Form.Item></Col>
      <Col xs={24} md={12}><Form.Item name="legal_name" label="Legal name (if different)"><Input /></Form.Item></Col>
      <Col xs={24} sm={12} lg={6}>
        <Form.Item name="constitution" label="Constitution">
          <Select allowClear placeholder="Optional" options={(meta?.constitutions ?? []).map((c) => ({ value: c.key, label: c.label }))} />
        </Form.Item>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        {/* stored as YYYY-MM-DD; the picker works on dayjs */}
        <Form.Item name="incorporation_date" label="Date of incorporation"
                   getValueProps={(v?: string | null) => ({ value: v ? dayjs(v) : null })}
                   normalize={(d: dayjs.Dayjs | null) => (d ? d.format("YYYY-MM-DD") : null)}>
          <DatePicker format="DD-MM-YYYY" placeholder="Optional" style={{ width: "100%" }} disabledDate={(d) => d.isAfter(dayjs(), "day")} />
        </Form.Item>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Form.Item name="cin" label="CIN / LLPIN" normalize={(v: string) => (v || "").toUpperCase().trim()}
                   rules={[{ validator: (_, v) => (!v || CIN_RE.test(v) || LLPIN_RE.test(v) ? Promise.resolve() : Promise.reject(new Error("Not a valid CIN or LLPIN"))) }]}>
          <Input maxLength={21} placeholder="Optional" onChange={(e) => {
            const c = constitutionOf(e.target.value.toUpperCase().trim());  // fill the constitution the CIN tells, if not chosen
            if (c && !form.getFieldValue("constitution")) form.setFieldsValue({ constitution: c });
          }} />
        </Form.Item>
      </Col>
      <Col xs={24} sm={12} lg={6}><Form.Item name="phone" label="Phone"><Input /></Form.Item></Col>
      <Col xs={24} sm={12}><Form.Item name="email" label="Email (printed on bills)"><Input type="email" /></Form.Item></Col>
      <Col xs={24} sm={12}><Form.Item name="website" label="Website"><Input /></Form.Item></Col>
    </Row>
  );
}

const TAX_EXTRA: { key: string; label: string; kind?: "date" | "type"; placeholder?: string; upper?: boolean; pattern?: [RegExp, string] }[] = [
  { key: "gst_reg_type", label: "GST registration type", kind: "type" },
  { key: "gst_reg_date", label: "GST registration date", kind: "date" },
  { key: "lut_arn", label: "LUT ARN (exports without tax)", upper: true },
  { key: "lut_valid_upto", label: "LUT valid up to", kind: "date" },
  { key: "iec", label: "Import export code (IEC)", upper: true, pattern: [/^[A-Z0-9]{10}$/, "IEC is 10 letters or digits"] },
  { key: "udyam", label: "Udyam (MSME) number", upper: true, placeholder: "UDYAM-TS-00-0000000", pattern: [/^UDYAM-[A-Z]{2}-\d{2}-\d{7}$/, "Looks like UDYAM-TS-00-0000000"] },
  { key: "ptrc", label: "Professional tax (PTRC)", upper: true },
  { key: "ptec", label: "Professional tax (PTEC)", upper: true },
  { key: "pf", label: "PF establishment code", upper: true },
  { key: "esi", label: "ESI code" },
];

/** GSTIN, state, PAN and TAN; with `extended`, the other registrations kept under `tax_info`: Settings > Tax info. */
export function TaxFields({ extended }: { extended?: boolean }) {
  const { meta } = useBiz();
  const form = Form.useFormInstance();
  return (
    <Row gutter={12}>
      <Col xs={24} sm={12} lg={6}>
        <Form.Item name="gstin" label="GSTIN" normalize={(v: string) => (v || "").toUpperCase().trim()}
                   rules={[{ validator: (_, v) => (!v || validGstin(v) ? Promise.resolve() : Promise.reject(new Error("This GSTIN is not valid"))) }]}>
          <Input maxLength={15} placeholder="Leave empty if not registered" onChange={(e) => {
            const g = e.target.value.toUpperCase().trim();  // show the state and PAN the GSTIN carries straight away
            if (validGstin(g)) form.setFieldsValue({ state_code: g.slice(0, 2), ...(form.getFieldValue("pan") ? {} : { pan: g.slice(2, 12) }) });
          }} />
        </Form.Item>
      </Col>
      <Col xs={24} sm={12} lg={6}>
        <Form.Item noStyle shouldUpdate={(a, b) => a.gstin !== b.gstin}>
          {({ getFieldValue }) => (
            <Form.Item name="state_code" label={getFieldValue("gstin") ? "State (from the GSTIN)" : "State"}
                       rules={[{ required: !getFieldValue("gstin"), message: "Choose the state" }]}>
              <Select showSearch optionFilterProp="label" disabled={!!getFieldValue("gstin") || undefined}
                      options={(meta?.states ?? []).filter((s) => s.code !== "96").map((s) => ({ value: s.code, label: `${s.code} - ${s.name}` }))} />
            </Form.Item>
          )}
        </Form.Item>
      </Col>
      <Col xs={24} sm={12} lg={6}><Form.Item name="pan" label="PAN" normalize={(v: string) => (v || "").toUpperCase()}><Input maxLength={10} /></Form.Item></Col>
      {extended && (
        <Col xs={24} sm={12} lg={6}>
          <Form.Item name="tan" label="TAN" normalize={(v: string) => (v || "").toUpperCase().trim()}
                     rules={[{ validator: (_, v) => (!v || TAN_RE.test(v) ? Promise.resolve() : Promise.reject(new Error("Not a valid TAN"))) }]}>
            <Input maxLength={10} placeholder="Optional" />
          </Form.Item>
        </Col>)}
      {extended && TAX_EXTRA.map((f) => (
        <Col xs={24} sm={12} lg={6} key={f.key}>
          {f.kind === "date" ? (
            <Form.Item name={["tax_info", f.key]} label={f.label}
                       getValueProps={(v?: string | null) => ({ value: v ? dayjs(v) : null })}
                       normalize={(d: dayjs.Dayjs | null) => (d ? d.format("YYYY-MM-DD") : "")}>
              <DatePicker format="DD-MM-YYYY" placeholder="Optional" style={{ width: "100%" }} />
            </Form.Item>
          ) : f.kind === "type" ? (
            <Form.Item name={["tax_info", f.key]} label={f.label}>
              <Select allowClear placeholder="Optional" options={(meta?.gst_reg_types ?? []).map((t) => ({ value: t.key, label: t.label }))} />
            </Form.Item>
          ) : (
            <Form.Item name={["tax_info", f.key]} label={f.label} normalize={f.upper ? (v: string) => (v || "").toUpperCase().trim() : undefined}
                       rules={f.pattern ? [{ validator: (_, v) => (!v || f.pattern![0].test(v) ? Promise.resolve() : Promise.reject(new Error(f.pattern![1]))) }] : undefined}>
              <Input placeholder={f.placeholder ?? "Optional"} maxLength={60} />
            </Form.Item>
          )}
        </Col>
      ))}
    </Row>
  );
}

/** The main office address (printed on bills): Address page, and the first business's setup. */
export function AddressFields() {
  return (
    <Row gutter={12}>
      <Col xs={24}><Form.Item name="address" label="Address"><Input.TextArea rows={2} /></Form.Item></Col>
      <Col xs={24} sm={12}><Form.Item name="city" label="City"><Input /></Form.Item></Col>
      <Col xs={24} sm={12}><Form.Item name="pincode" label="Pincode"><Input maxLength={6} /></Form.Item></Col>
    </Row>
  );
}

/** Everything a new business needs on one form (Add a business). */
export function BusinessFields() {
  return (<><ProfileFields /><TaxFields /><AddressFields /></>);
}

export default function Setup() {
  const [form] = Form.useForm();
  const { select, refetch } = useBiz();
  const qc = useQueryClient();
  const nav = useNavigate();
  const { message } = App.useApp();
  const save = useMutation({
    mutationFn: (v: Record<string, unknown>) => api<Business>("/businesses", { method: "POST", body: { bank: {}, terms: [], ...v } }),
    onSuccess: (b) => {
      message.success(`${b.name} added`);
      // Put the new business in the list before leaving, or the dashboard's guard still sees "no business" and sends us back here.
      qc.setQueryData<Business[]>(["businesses"], (old) => [...(old ?? []).filter((x) => x.id !== b.id), b]);
      select(b.id);
      refetch();
      nav("/", { replace: true });
    },
    onError: (e: Error) => message.error(e.message),
  });
  return (
    <PageContainer width="form">
      <PageHeader title="Add a business" subtitle="The business whose bills you will keep: its name and GSTIN print on every bill." />
      <SectionCard title="Business">
        <Form form={form} layout="vertical" className="pb-form-tight" onFinish={(v) => save.mutate(v)} requiredMark>
          <FormJson form={form} kind="bills-business" />
          <BusinessFields />
          <Button type="primary" htmlType="submit" loading={save.isPending}>Save business</Button>
        </Form>
      </SectionCard>
    </PageContainer>
  );
}
