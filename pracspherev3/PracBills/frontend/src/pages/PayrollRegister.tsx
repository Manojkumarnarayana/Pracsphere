/** Accountant > Payroll & PF Register: per wage month, the EPFO return (ECR) figures, the challan, and the journals that
 * book the salary, the employer's PF cost and the salary payment, checked against each other. */
import { CloudUploadOutlined, DeleteOutlined, PlusOutlined, PrinterOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, Col, DatePicker, Drawer, Form, Input, InputNumber, Popconfirm, Row, Select, Space, Switch, Typography, Upload } from "antd";
import dayjs from "dayjs";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { download } from "../api/client";
import Attachments, { uploadForm } from "../components/Attachments";
import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, ErrorState, errorStatus, PageHeader, SectionCard, StatCard, StatGrid, StatusTag, FormJson } from "../components/ui";
import { bapi, useBiz } from "../lib/biz";
import { dmy, money } from "../lib/format";

interface JRef { id: string; number: string; date: string; voucher_type: string; total: string }
interface Check { item: string; register: string; books: string | null; where: string; ok: boolean }
interface Month {
  id: string; month: string; label: string; members: number; covered: boolean; notes: string; ecr_return_id: string; ecr_uploaded_on: string | null;
  challan_trrn: string; paid_on: string | null; documents: number; gross: string; epf_wages: string; edli_wages: string; ee_epf: string;
  er_epf: string; er_eps: string; edli: string; admin: string; net_pay: string; salary_journal_id: string | null; employer_journal_id: string | null;
  payment_journal_id: string | null; salary_journal: JRef | null; employer_journal: JRef | null; payment_journal: JRef | null;
  agrees: boolean; differences: number; checks?: Check[]; suggested?: Record<string, string | null>;
}
interface JournalLite { id: string; number: string; journal_date: string; voucher_type: string; total: string; notes: string }

const MONEY_FIELDS: [string, string][] = [["gross", "Gross wages"], ["epf_wages", "EPF wages"], ["edli_wages", "EDLI wages"], ["ee_epf", "Employee PF (EE)"],
  ["er_epf", "Employer EPF (ER)"], ["er_eps", "Employer EPS"], ["edli", "EDLI (0.5%)"], ["admin", "Admin charges"], ["net_pay", "Net pay"]];

function JournalPick({ value, onChange, journals }: { value?: string | null; onChange?: (v: string | null) => void; journals: JournalLite[] }) {
  return <Select allowClear showSearch size="small" value={value ?? undefined} onChange={(v) => onChange?.(v ?? null)} optionFilterProp="label" style={{ width: "100%" }}
                 options={journals.map((j) => ({ value: j.id, label: `${dmy(j.journal_date)} ${j.voucher_type} ${j.number}  ₹${money(j.total)}  ${j.notes.slice(0, 50)}` }))} />;
}

export default function PayrollRegister() {
  const { bid, fy, range } = useBiz();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const [editing, setEditing] = useState<Month | null | undefined>(undefined);
  const list = useQuery({ queryKey: ["payroll-register", bid, fy], enabled: !!bid,
                          queryFn: () => bapi<{ items: Month[]; totals: Record<string, string>; agree: number; total: number }>(bid, `/payroll-register?fy=${fy}`) });
  const journals = useQuery({ queryKey: ["journals", bid, "payroll", fy], enabled: !!bid && editing !== undefined,
                              queryFn: () => bapi<{ items: JournalLite[] }>(bid, `/journals?from=${range.from}&to=${dayjs(range.to).add(2, "month").format("YYYY-MM-DD")}`) });
  const detail = useQuery({ queryKey: ["payroll-month", bid, editing?.id], enabled: !!editing?.id,
                            queryFn: () => bapi<Month>(bid, `/payroll-register/${editing?.id}`) });
  useEffect(() => {
    if (editing === undefined) return;
    const m = editing;
    form.resetFields();
    form.setFieldsValue(m ? { ...m, month: dayjs(m.month), ecr_uploaded_on: m.ecr_uploaded_on ? dayjs(m.ecr_uploaded_on) : null,
                              paid_on: m.paid_on ? dayjs(m.paid_on) : null, ...Object.fromEntries(MONEY_FIELDS.map(([k]) => [k, Number((m as never)[k])])) }
                          : { covered: true, members: 1 });
  }, [editing]); // eslint-disable-line react-hooks/exhaustive-deps
  const refresh = () => { void qc.invalidateQueries({ queryKey: ["payroll-register", bid] }); void qc.invalidateQueries({ queryKey: ["payroll-month", bid] }); };
  const save = useMutation({
    mutationFn: (v: Record<string, unknown>) => {
      const body = { ...v, month: (v.month as dayjs.Dayjs).format("YYYY-MM-01"), ecr_uploaded_on: v.ecr_uploaded_on ? (v.ecr_uploaded_on as dayjs.Dayjs).format("YYYY-MM-DD") : null,
                     paid_on: v.paid_on ? (v.paid_on as dayjs.Dayjs).format("YYYY-MM-DD") : null };
      return bapi<Month>(bid, editing?.id ? `/payroll-register/${editing.id}` : "/payroll-register", { method: editing?.id ? "PUT" : "POST", body });
    },
    onSuccess: (m) => { message.success(`${m.label} saved`); refresh(); setEditing(m); },
    onError: (e: Error) => message.error(e.message),
  });
  const del = useMutation({ mutationFn: (id: string) => bapi(bid, `/payroll-register/${id}`, { method: "DELETE" }),
                            onSuccess: () => { refresh(); setEditing(undefined); }, onError: (e: Error) => message.error(e.message) });
  const read = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append("file", f); return uploadForm<Record<string, string | number | null>>(bid, "/payroll-register/read", fd); },
    onSuccess: (r) => {
      const patch: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(r)) {
        if (k === "kind" || v === null) continue;
        if (k === "month" || k === "ecr_uploaded_on" || k === "paid_on") patch[k] = dayjs(String(v));
        else if (MONEY_FIELDS.some(([f]) => f === k) || k === "members") patch[k] = Number(v);
        else patch[k] = v;
      }
      form.setFieldsValue(patch);
      message.success(r.kind === "ecr" ? "Figures read from the EPFO return: check them and save" : "TRRN and payment date read from the receipt");
    },
    onError: (e: Error) => message.error(e.message),
  });
  const print = useMutation({ mutationFn: () => download(`/b/${bid}/payroll-register/bundle?fy=${fy}`, undefined, `Payroll_Support_${fy}.pdf`),
                              onError: (e: Error) => message.error(e.message) });
  const m = detail.data ?? editing ?? null;
  const js = journals.data?.items ?? [];
  return (
    <PageContainer>
      <PageHeader title="Payroll & PF Register" subtitle="Each wage month's EPFO return, challan and payment, tied to the salary, employer PF and salary payment entries in the books."
                  actions={<Space><Button icon={<PrinterOutlined />} loading={print.isPending} onClick={() => print.mutate()}>Print support</Button>
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => setEditing(null)}>Add month</Button></Space>} />
      <StatGrid>
        <StatCard label="Months" value={list.data?.total ?? "-"} tone="blue" />
        <StatCard label="Agree with the books" value={list.data?.agree ?? "-"} tone="green" />
        <StatCard label="Gross wages" value={`₹ ${money(list.data?.totals.gross ?? 0)}`} tone="slate" />
        <StatCard label="Employee + employer PF" value={`₹ ${money(Number(list.data?.totals.ee_epf ?? 0) + Number(list.data?.totals.er_epf ?? 0) + Number(list.data?.totals.er_eps ?? 0))}`} tone="purple" />
      </StatGrid>
      <SectionCard flush>
        {list.isError ? <ErrorState resource="payroll register" status={errorStatus(list.error)} onRetry={() => void list.refetch()} /> : (
          <DataTable size="small" rowKey="id" loading={list.isLoading} dataSource={list.data?.items ?? []} pagination={false}
                     locale={{ emptyText: <EmptyState compact title="No months yet" description="Add a month, or read its EPFO Return Statement PDF." /> }}
                     onRow={(r) => ({ onDoubleClick: () => setEditing(r) })}
                     columns={[
                       { title: "Month", dataIndex: "label", width: 90, render: (v, r) => <Button type="link" size="small" onClick={() => setEditing(r)}>{v}</Button> },
                       { title: "Gross", dataIndex: "gross", align: "right", width: 100, render: (v) => money(v) },
                       { title: "EE PF", dataIndex: "ee_epf", align: "right", width: 80, render: (v) => money(v, true) },
                       { title: "ER PF", dataIndex: "er_epf", align: "right", width: 80, render: (v) => money(v, true) },
                       { title: "EDLI", dataIndex: "edli", align: "right", width: 70, render: (v) => money(v, true) },
                       { title: "Admin", dataIndex: "admin", align: "right", width: 70, render: (v) => money(v, true) },
                       { title: "ECR return", dataIndex: "ecr_return_id", width: 130, render: (v, r) => r.covered ? v : <StatusTag tone="slate" outline>not covered</StatusTag> },
                       { title: "Paid on", dataIndex: "paid_on", width: 100, render: dmy },
                       { title: "Salary entry", key: "sj", width: 100, render: (_, r) => r.salary_journal ? <Link to={`/accountant/journals/${r.salary_journal.id}`}>{r.salary_journal.number}</Link> : "" },
                       { title: "PF entry", key: "ej", width: 90, render: (_, r) => r.employer_journal ? <Link to={`/accountant/journals/${r.employer_journal.id}`}>{r.employer_journal.number}</Link> : "" },
                       { title: "Payment", key: "pj", width: 90, render: (_, r) => r.payment_journal ? <Link to={`/accountant/journals/${r.payment_journal.id}`}>{r.payment_journal.number}</Link> : "" },
                       { title: "Docs", dataIndex: "documents", width: 60, align: "right" },
                       { title: "Books", dataIndex: "agrees", width: 110, render: (v, r) => v ? <StatusTag tone="green">agree</StatusTag> : <StatusTag tone="red">{r.differences} differ</StatusTag> },
                     ]} />
        )}
      </SectionCard>
      <Drawer open={editing !== undefined} onClose={() => setEditing(undefined)} size={880} title={m ? `Payroll ${m.label}` : "Add payroll month"}
              footer={<Space style={{ justifyContent: "space-between", width: "100%" }}>
                <Space><Button type="primary" loading={save.isPending} onClick={() => form.submit()}>Save</Button><Button onClick={() => setEditing(undefined)}>Close</Button></Space>
                {m?.id && <Popconfirm title="Delete this month and its documents?" onConfirm={() => del.mutate(m.id)}><Button danger icon={<DeleteOutlined />}>Delete</Button></Popconfirm>}</Space>}>
        <Space style={{ marginBottom: 12 }}>
          <Upload accept=".pdf" showUploadList={false} beforeUpload={(f) => { read.mutate(f); return false; }}>
            <Button icon={<CloudUploadOutlined />} loading={read.isPending}>Read EPFO PDF (return or payment receipt)</Button>
          </Upload>
          <Typography.Text type="secondary">Fills the form; nothing is saved until you press Save. Attach the PDF below after saving.</Typography.Text>
        </Space>
        <Form form={form} layout="vertical" size="small" onFinish={(v) => save.mutate(v)}>
          <FormJson form={form} kind="bills-payroll-entry" />
          <Row gutter={12}>
            <Col span={6}><Form.Item name="month" label="Wage month" rules={[{ required: true }]}><DatePicker picker="month" format="MMM-YYYY" style={{ width: "100%" }} /></Form.Item></Col>
            <Col span={4}><Form.Item name="members" label="Members"><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>
            <Col span={6}><Form.Item name="covered" label="Under EPF this month" valuePropName="checked"><Switch /></Form.Item></Col>
          </Row>
          <Row gutter={12}>
            {MONEY_FIELDS.map(([k, label]) => <Col span={6} key={k}><Form.Item name={k} label={label}><InputNumber min={0} style={{ width: "100%" }} /></Form.Item></Col>)}
          </Row>
          <Row gutter={12}>
            <Col span={6}><Form.Item name="ecr_return_id" label="ECR return file id"><Input maxLength={40} /></Form.Item></Col>
            <Col span={6}><Form.Item name="ecr_uploaded_on" label="ECR filed on"><DatePicker format="DD-MM-YYYY" style={{ width: "100%" }} /></Form.Item></Col>
            <Col span={6}><Form.Item name="challan_trrn" label="Challan TRRN"><Input maxLength={40} /></Form.Item></Col>
            <Col span={6}><Form.Item name="paid_on" label="PF paid on"><DatePicker format="DD-MM-YYYY" style={{ width: "100%" }} /></Form.Item></Col>
          </Row>
          <Row gutter={12}>
            <Col span={8}><Form.Item name="salary_journal_id" label="Salary entry"><JournalPick journals={js} /></Form.Item></Col>
            <Col span={8}><Form.Item name="employer_journal_id" label="Employer PF entry"><JournalPick journals={js} /></Form.Item></Col>
            <Col span={8}><Form.Item name="payment_journal_id" label="Salary payment"><JournalPick journals={js} /></Form.Item></Col>
          </Row>
          {m?.suggested && Object.values(m.suggested).some(Boolean) && Object.entries(m.suggested).some(([k, v]) => v && (m as never)[k] !== v) &&
            <Alert type="info" showIcon style={{ marginBottom: 12 }} title="PracBills found entries that look like this month's"
                   action={<Button size="small" onClick={() => form.setFieldsValue(Object.fromEntries(Object.entries(m.suggested ?? {}).filter(([, v]) => v)))}>Use them</Button>} />}
          <Form.Item name="notes" label="Notes"><Input.TextArea autoSize={{ minRows: 2, maxRows: 6 }} /></Form.Item>
        </Form>
        {m?.checks && <SectionCard flush title={m.agrees ? "Books agree with the register" : `${m.differences} item(s) differ`}>
          <DataTable size="small" rowKey="item" pagination={false} dataSource={m.checks} sortable={false} filterable={false}
                     columns={[{ title: "Item", dataIndex: "item" }, { title: "Register", dataIndex: "register", align: "right", width: 110, render: (v) => money(v) },
                               { title: "Books", dataIndex: "books", align: "right", width: 110, render: (v) => v === null ? "not linked" : money(v) },
                               { title: "From", dataIndex: "where", width: 260 },
                               { title: "", dataIndex: "ok", width: 90, render: (v) => v ? <StatusTag tone="green">agrees</StatusTag> : <StatusTag tone="red">differs</StatusTag> }]} />
        </SectionCard>}
        {m?.id && <Attachments entityType="payroll_month" entityId={m.id} defaultKind="ecr" onChange={refresh} />}
      </Drawer>
    </PageContainer>
  );
}
