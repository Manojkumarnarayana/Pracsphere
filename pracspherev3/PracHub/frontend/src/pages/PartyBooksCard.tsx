// Books of record per party (gap1 P1-05, decision D5): PracFinance or Tally (through PracSync).
// PracFinance refuses ledger posting for a Tally company; PracSync refuses Tally write-back for a PracFinance company.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Descriptions, Input, Modal, Select, Space, Typography } from "antd";
import { useState } from "react";
import { api } from "../api/client";
import { atLeastLv, errorText, fmtDateTime, useMe } from "../components/common";
import { StatusTag } from "../components/ui";
import SectionCard from "../components/ui/SectionCard";

type Books = { party_id: string; books_system: "pracfinance" | "tally" | null; label: string; note: string; set_by: string | null; set_at: string | null };

const OPTIONS = [
  { value: "pracfinance", label: "PracFinance" },
  { value: "tally", label: "Tally (through PracSync)" },
  { value: "", label: "Not set" },
];

export default function PartyBooksCard({ partyId }: { partyId: string }) {
  const me = useMe();
  const canChange = atLeastLv(me.data?.hub_level, "manager");
  const qc = useQueryClient();
  const { message } = App.useApp();
  const q = useQuery({ queryKey: ["books", partyId], queryFn: () => api<Books>(`/parties/${partyId}/books-system`) });
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState<string>("");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const b = q.data;
  const save = async () => {
    setSaving(true);
    try {
      await api(`/parties/${partyId}/books-system`, { method: "PUT", body: { books_system: value || null, note } });
      message.success("Books of record saved");
      qc.invalidateQueries({ queryKey: ["books", partyId] });
      setOpen(false);
    } catch (e) {
      message.error(errorText(e));
    } finally {
      setSaving(false);
    }
  };
  return (
    <SectionCard title="Books of record" style={{ marginTop: 16 }}
      extra={canChange && b && <Button onClick={() => { setValue(b.books_system || ""); setNote(b.note || ""); setOpen(true); }}>Change</Button>}>
      {q.error ? <Typography.Text type="danger">{errorText(q.error)}</Typography.Text> : (
        <Descriptions size="small" column={1} items={[
          { key: "s", label: "Kept in", children: b ? <StatusTag tone={b.books_system ? "blue" : "slate"}>{b.label}</StatusTag> : "…" },
          { key: "e", label: "Effect", children: !b?.books_system ? "Not set: each finance app keeps its own default."
            : b.books_system === "tally" ? "PracFinance refuses ledger posting for this company; entries are made in Tally."
            : "PracSync refuses Tally write-back for this company; entries are posted in PracFinance." },
          ...(b?.note ? [{ key: "n", label: "Note", children: b.note }] : []),
          ...(b?.set_at ? [{ key: "w", label: "Set", children: `${fmtDateTime(b.set_at)} by ${b.set_by}` }] : []),
        ]} />
      )}
      <Modal title="Books of record" open={open} onCancel={() => setOpen(false)} okText="Save" confirmLoading={saving} onOk={save} destroyOnHidden>
        <Space orientation="vertical" style={{ width: "100%" }}>
          <Typography.Paragraph type="secondary">PracGST and reports read this company's books from the system chosen here.
            Changing it switches posting off in the other system.</Typography.Paragraph>
          <Select style={{ width: "100%" }} value={value} onChange={setValue} options={OPTIONS} />
          <Input.TextArea rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (optional)" />
        </Space>
      </Modal>
    </SectionCard>
  );
}
