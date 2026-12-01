/** Read-only view of a bank account, with copy and WhatsApp buttons for its details. Used by Settings and Banking. */
import { CopyOutlined, EditOutlined, EyeOutlined, WhatsAppOutlined } from "@ant-design/icons";
import { App, Button, Drawer, Space, Tooltip, Typography } from "antd";

import { KeyValueGrid, StatusTag } from "./ui";
import { bankShareText, copyText, whatsappUrl, type BankAcct } from "../lib/bank";
import { dmy, money } from "../lib/format";

export function useCopyBank() {
  const { message } = App.useApp();
  return (a: BankAcct) => copyText(bankShareText(a)).then(() => message.success(`${a.name}: bank details copied`),
                                                        () => message.error("Could not copy; select the text and copy it"));
}

/** Small icon buttons for a table row: view and copy (edit is passed in by the page). */
export function BankRowActions({ account, onView, onEdit }: { account: BankAcct; onView: () => void; onEdit?: () => void }) {
  const copy = useCopyBank();
  return (
    <Space size={4}>
      <Tooltip title="View"><Button size="small" icon={<EyeOutlined />} aria-label={`View ${account.name}`} onClick={onView} /></Tooltip>
      {account.account_type === "bank" &&
        <Tooltip title="Copy bank details"><Button size="small" icon={<CopyOutlined />} aria-label={`Copy ${account.name} bank details`} onClick={() => void copy(account)} /></Tooltip>}
      {onEdit && !account.archived &&
        <Tooltip title="Edit"><Button size="small" icon={<EditOutlined />} aria-label={`Edit ${account.name}`} onClick={onEdit} /></Tooltip>}
    </Space>
  );
}

export function BankStatusTags({ account, printing }: { account: BankAcct; printing?: boolean }) {
  return (
    <>
      {printing && <StatusTag tone="blue" outline>Prints on bills</StatusTag>}
      {!printing && account.is_primary && <StatusTag tone="blue" outline>Primary</StatusTag>}
      {account.archived ? <StatusTag tone="slate">Archived</StatusTag> : !account.is_active && <StatusTag tone="slate" outline>Inactive</StatusTag>}
    </>
  );
}

export default function BankView({ account, onClose, onEdit }: { account: BankAcct | null; onClose: () => void; onEdit?: (a: BankAcct) => void }) {
  const copy = useCopyBank();
  const a = account;
  const card = a?.account_type === "credit_card";
  return (
    <Drawer open={!!a} onClose={onClose} size={520} title={a ? a.name : ""}
            footer={a && <Space style={{ justifyContent: "space-between", width: "100%" }} wrap>
              <Space>
                {!card && <Button icon={<CopyOutlined />} onClick={() => void copy(a)}>Copy details</Button>}
                {!card && <Button icon={<WhatsAppOutlined />} href={whatsappUrl(bankShareText(a))} target="_blank" rel="noopener noreferrer">Send on WhatsApp</Button>}
              </Space>
              {onEdit && !a.archived && <Button type="primary" icon={<EditOutlined />} onClick={() => onEdit(a)}>Edit</Button>}
            </Space>}>
      {a && (
        <>
          <Space size={6} wrap style={{ marginBottom: 12 }}>
            <Typography.Text code>{a.bank_key}</Typography.Text>
            <BankStatusTags account={a} />
          </Space>
          <KeyValueGrid minColumnWidth={200} items={[
            { label: "Bank key", value: a.bank_key },
            { label: "Type", value: card ? "Credit card" : a.account_kind_label || "Bank" },
            ...(card ? [] : [{ label: "Account holder", value: a.account_name || "-" }]),
            { label: "Bank", value: a.bank_name || "-" },
            { label: card ? "Card number (last 4)" : "Account number", value: a.account_no || "-" },
            ...(card ? [] : [
              { label: "IFSC", value: a.ifsc || "-" }, { label: "Branch", value: a.branch || "-" },
              { label: "MICR", value: a.micr || "-" }, { label: "SWIFT", value: a.swift || "-" }, { label: "UPI ID", value: a.upi || "-" }]),
            { label: "Opening balance", value: `${money(a.opening_balance)}${a.opening_date ? ` as on ${dmy(a.opening_date)}` : ""}` },
            ...(a.code ? [{ label: "Account code", value: a.code }] : []),
            ...(a.archived_at ? [{ label: "Archived on", value: dmy(a.archived_at.slice(0, 10)) }] : []),
          ]} />
          {a.description && <p className="pb-muted" style={{ marginTop: 12 }}>{a.description}</p>}
          {!card && (
            <>
              <Typography.Text type="secondary" style={{ display: "block", marginTop: 16, marginBottom: 4 }}>What Copy details gives you</Typography.Text>
              <pre className="pb-share-text">{bankShareText(a)}</pre>
            </>
          )}
        </>
      )}
    </Drawer>
  );
}
