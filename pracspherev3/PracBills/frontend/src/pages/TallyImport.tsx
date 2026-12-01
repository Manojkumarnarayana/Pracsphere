/** Accountant > Import from Tally: preview a Tally Day Book / Masters XML, check each ledger's account type, import the
 * vouchers as journals, and check the result against a Tally Trial Balance. */
import { CheckCircleOutlined, CloudUploadOutlined, ImportOutlined } from "@ant-design/icons";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Alert, App, Button, DatePicker, Select, Space, Tabs, Typography, Upload } from "antd";
import dayjs from "dayjs";
import { useState } from "react";
import { Link } from "react-router-dom";

import { uploadForm } from "../components/Attachments";
import PageContainer from "../components/layout/PageContainer";
import { DataTable, EmptyState, PageHeader, SectionCard, StatCard, StatGrid, StatusTag } from "../components/ui";
import { useBiz } from "../lib/biz";
import { dmy, money } from "../lib/format";
import { useAccountTypes } from "./Accountant";

interface LedgerRow { ledger: string; group: string; opening: string; account_id: string | null; account: string | null; account_type: string; why: string }
interface VoucherRow { guid: string; date: string; voucher_type: string; number: string; pracbills_number: string; narration: string; amount: string; already: boolean; skip_reason: string }
interface Preview {
  company: string; kinds: string[]; ledgers: LedgerRow[]; vouchers: VoucherRow[];
  summary: { vouchers: number; new: number; already: number; skipped: number; by_type: Record<string, number>; from: string | null; to: string | null; openings: number; new_accounts: number };
}
interface VerifyRow { ledger: string; tally: string; pracbills: string | null; difference: string; ok: boolean }

export default function TallyImport() {
  const { bid, biz, fy } = useBiz();
  const qc = useQueryClient();
  const { message } = App.useApp();
  const types = useAccountTypes();
  const [file, setFile] = useState<File | null>(null);
  const [prev, setPrev] = useState<Preview | null>(null);
  const [map, setMap] = useState<Record<string, string>>({});
  const [result, setResult] = useState<{ journals: number; accounts_created: number; skipped: { number: string; reason: string }[] } | null>(null);
  const [tb, setTb] = useState<File | null>(null);
  const [asOn, setAsOn] = useState(`${Number(fy.slice(0, 4)) + 1}-03-31`);
  const [from, setFrom] = useState(`${fy.slice(0, 4)}-04-01`);
  const [check, setCheck] = useState<{ rows: VerifyRow[]; agree: boolean; differences: number } | null>(null);

  const preview = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append("file", f); return uploadForm<Preview>(bid, "/tally/preview", fd); },
    onSuccess: (p) => { setPrev(p); setResult(null); setMap(Object.fromEntries(p.ledgers.map((l) => [l.ledger, l.account_type]))); },
    onError: (e: Error) => message.error(e.message),
  });
  const run = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      fd.append("file", file as File);
      fd.append("mapping", JSON.stringify(Object.fromEntries((prev?.ledgers ?? []).map((l) => [l.ledger, l.account_id ? { account_id: l.account_id } : { account_type: map[l.ledger] }]))));
      return uploadForm<{ journals: number; accounts_created: number; skipped: { number: string; reason: string }[] }>(bid, "/tally/import", fd);
    },
    onSuccess: (r) => {
      setResult(r); message.success(`${r.journals} vouchers imported`);
      for (const k of ["journals", "accounts", "evidence", "dashboard"]) void qc.invalidateQueries({ queryKey: [k, bid] });
      if (file) preview.mutate(file);
    },
    onError: (e: Error) => message.error(e.message),
  });
  const verify = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append("file", f); fd.append("as_on", asOn); fd.append("period_from", from);
                               return uploadForm<{ rows: VerifyRow[]; agree: boolean; differences: number }>(bid, "/tally/verify", fd); },
    onSuccess: setCheck, onError: (e: Error) => message.error(e.message),
  });
  const typeOptions = [...new Set((types.data ?? []).map((t) => t.group))].map((g) => ({
    label: g, options: (types.data ?? []).filter((t) => t.group === g).map((t) => ({ value: t.key, label: t.label })) }));
  const companyDiffers = prev && prev.company && biz && !prev.company.toLowerCase().includes(biz.name.toLowerCase().split(" ")[0]);

  return (
    <PageContainer>
      <PageHeader title="Import from Tally" subtitle="Bring a client's Tally books in: every voucher becomes a journal that keeps its Tally voucher type, number and narration; every ledger becomes an account." />
      <Tabs items={[
        { key: "import", label: "Import Day Book", children: (<>
          <SectionCard>
            <Space wrap align="center">
              <Upload accept=".xml" showUploadList={false} beforeUpload={(f) => { setFile(f); preview.mutate(f); return false; }}>
                <Button type="primary" icon={<CloudUploadOutlined />} loading={preview.isPending}>Choose Tally XML</Button>
              </Upload>
              <Typography.Text type="secondary">{file ? file.name : "In Tally: Display > Day Book (F2 period) > Alt+E Export > XML. A Masters export (with groups) can be added the same way."}</Typography.Text>
            </Space>
          </SectionCard>
          {prev && <>
            {companyDiffers && <Alert type="warning" showIcon style={{ marginBottom: 12 }} title={`The file is from "${prev.company}", but you are in ${biz?.name}. Switch business first if this is not intended.`} />}
            <StatGrid>
              <StatCard label="Vouchers in file" value={prev.summary.vouchers} tone="blue" />
              <StatCard label="To import" value={prev.summary.new} tone="green" />
              <StatCard label="Already imported" value={prev.summary.already} tone="slate" />
              <StatCard label="Skipped (cancelled / not balanced)" value={prev.summary.skipped} tone={prev.summary.skipped ? "orange" : "slate"} />
              <StatCard label="New accounts" value={prev.summary.new_accounts} tone="purple" />
            </StatGrid>
            <SectionCard flush title={`Ledgers (${prev.ledgers.length}): check the account type of each new one`}>
              <DataTable size="small" rowKey="ledger" dataSource={prev.ledgers} pagination={false}
                         columns={[
                           { title: "Tally ledger", dataIndex: "ledger" },
                           { title: "Tally group", dataIndex: "group", width: 160 },
                           { title: "Opening", dataIndex: "opening", width: 110, align: "right", render: (v) => money(v, true) },
                           { title: "PracBills account type", key: "t", width: 260, render: (_, r) => r.account_id
                             ? <span>{r.account} <StatusTag tone="green" outline>existing</StatusTag></span>
                             : <Select size="small" style={{ width: "100%" }} value={map[r.ledger]} options={typeOptions} showSearch optionFilterProp="label"
                                       aria-label={`Account type for ${r.ledger}`} onChange={(v) => setMap((m) => ({ ...m, [r.ledger]: v }))} /> },
                           { title: "Why", dataIndex: "why", width: 220, render: (v) => v.startsWith("not") ? <StatusTag tone="orange">{v}</StatusTag> : v },
                         ]} />
            </SectionCard>
            <SectionCard flush title={`Vouchers ${prev.summary.from ? `${dmy(prev.summary.from)} to ${dmy(prev.summary.to)}` : ""}`}>
              <DataTable size="small" rowKey="guid" dataSource={prev.vouchers} pagination={{ pageSize: 50, hideOnSinglePage: true, showSizeChanger: false }}
                         columns={[
                           { title: "Date", dataIndex: "date", width: 100, render: dmy },
                           { title: "Type", dataIndex: "voucher_type", width: 100 },
                           { title: "Tally No.", dataIndex: "number", width: 80 },
                           { title: "PracBills No.", dataIndex: "pracbills_number", width: 110 },
                           { title: "Narration", dataIndex: "narration", ellipsis: true },
                           { title: "Amount", dataIndex: "amount", width: 120, align: "right", render: (v) => money(v) },
                           { title: "Status", key: "s", width: 150, render: (_, r) => r.already ? <StatusTag tone="slate">already imported</StatusTag>
                             : r.skip_reason ? <StatusTag tone="orange">skip: {r.skip_reason}</StatusTag> : <StatusTag tone="green">new</StatusTag> },
                         ]} />
            </SectionCard>
            <Space style={{ marginBottom: 16 }}>
              <Button type="primary" icon={<ImportOutlined />} disabled={!prev.summary.new && !prev.summary.openings} loading={run.isPending} onClick={() => run.mutate()}>
                Import {prev.summary.new} vouchers</Button>
              {result && <Typography.Text type="success"><CheckCircleOutlined /> {result.journals} vouchers and {result.accounts_created} accounts added.{" "}
                <Link to="/accountant/journals">Open journals</Link></Typography.Text>}
            </Space>
          </>}
        </>) },
        { key: "verify", label: "Check against Tally Trial Balance", children: (<>
          <SectionCard>
            <Space wrap>
              <span>Period from</span><DatePicker size="small" format="DD-MM-YYYY" value={dayjs(from)} allowClear={false} onChange={(d) => d && setFrom(d.format("YYYY-MM-DD"))} />
              <span>to</span><DatePicker size="small" format="DD-MM-YYYY" value={dayjs(asOn)} allowClear={false} onChange={(d) => d && setAsOn(d.format("YYYY-MM-DD"))} />
              <Upload accept=".xml" showUploadList={false} beforeUpload={(f) => { setTb(f); verify.mutate(f); return false; }}>
                <Button icon={<CloudUploadOutlined />} loading={verify.isPending}>Choose Tally Trial Balance XML</Button>
              </Upload>
              {tb && <Button size="small" onClick={() => verify.mutate(tb)}>Check again</Button>}
            </Space>
          </SectionCard>
          {check && <SectionCard flush title={check.agree ? "PracBills agrees with Tally" : `${check.differences} ledger(s) differ`}>
            <DataTable size="small" rowKey="ledger" dataSource={check.rows} pagination={false}
                       locale={{ emptyText: <EmptyState compact title="No ledgers in the file" /> }}
                       columns={[
                         { title: "Ledger", dataIndex: "ledger" },
                         { title: "Tally (Dr +)", dataIndex: "tally", align: "right", width: 140, render: (v) => money(v) },
                         { title: "PracBills (Dr +)", dataIndex: "pracbills", align: "right", width: 140, render: (v) => v === null ? "no account" : money(v) },
                         { title: "Difference", dataIndex: "difference", align: "right", width: 120, render: (v) => money(v, true) },
                         { title: "", dataIndex: "ok", width: 100, render: (v) => v ? <StatusTag tone="green">agrees</StatusTag> : <StatusTag tone="red">differs</StatusTag> },
                       ]} />
          </SectionCard>}
        </>) },
      ]} />
    </PageContainer>
  );
}
