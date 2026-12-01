import { BookOutlined, RobotOutlined, SendOutlined } from "@ant-design/icons";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { App, Button, Drawer, Input, Space, Tag, Typography } from "antd";
import { useEffect, useRef, useState } from "react";
import { askAssistant, AssistantReply } from "../api/ops";
import { atLeast, useAuth } from "../auth";
import PlanView from "./PlanView";
import RunbookForm from "./RunbookForm";

type Turn = { id: number; who: "you" | "assistant"; text: string; reply?: AssistantReply };

const STARTERS = ["start praclegal", "which apps are down?", "restart the degraded functional apps", "back up pracROC"];

/** "Ask AI": type what to do; the reply proposes actions and each runs only when you press its button. */
export default function AssistantDrawer({ open, onClose, initial }: { open: boolean; onClose: () => void; initial?: string }) {
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const canSave = atLeast(user, "manager");
  const [text, setText] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [saving, setSaving] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [turns]);

  const ask = useMutation({
    mutationFn: (q: string) => askAssistant(q),
    onSuccess: (reply) => setTurns((t) => [...t, { id: Date.now() + 1, who: "assistant", text: reply.reply, reply }]),
    onError: (e: Error) => setTurns((t) => [...t, { id: Date.now() + 1, who: "assistant", text: `Something went wrong: ${e.message}` }]),
  });

  const send = (q = text) => {
    const v = q.trim();
    if (!v || ask.isPending) return;
    setTurns((t) => [...t, { id: Date.now(), who: "you", text: v }]);
    setText("");
    ask.mutate(v);
  };
  useEffect(() => { if (open && initial) send(initial); }, [open, initial]);  // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Drawer open={open} onClose={onClose} size="default" title={<Space><RobotOutlined />Ask PracDevOps</Space>}
      styles={{ body: { display: "flex", flexDirection: "column", padding: 0 } }}>
      <div style={{ flex: 1, overflowY: "auto", padding: 16 }}>
        {turns.length === 0 && (
          <Space orientation="vertical" size={10}>
            <Typography.Text type="secondary">
              Say what to do with the stacks, for example "start praclegal". Nothing runs until you press the button I show you.
            </Typography.Text>
            <Space wrap size={6}>{STARTERS.map((s) => <Tag key={s} style={{ cursor: "pointer" }} onClick={() => send(s)}>{s}</Tag>)}</Space>
          </Space>)}
        <Space orientation="vertical" size={12} style={{ width: "100%" }}>
          {turns.map((t) => t.who === "you" ? (
            <div key={t.id} style={{ alignSelf: "flex-end", textAlign: "right" }}>
              <span style={{ display: "inline-block", background: "var(--pr-primary-soft)", borderRadius: "var(--pr-radius)", padding: "6px 10px" }}>{t.text}</span>
              {canSave && <div><Typography.Link style={{ fontSize: 12 }} onClick={() => setSaving(t.text)}><BookOutlined /> Save as runbook</Typography.Link></div>}
            </div>
          ) : (
            <Space key={t.id} orientation="vertical" size={8} style={{ width: "100%" }}>
              <Typography.Text>{t.text}</Typography.Text>
              {t.reply?.source === "ai" && <Typography.Text type="secondary" style={{ fontSize: 11 }}>read by pracAI</Typography.Text>}
              {t.reply && <PlanView plan={t.reply} onFollow={onClose} />}
              {(t.reply?.examples.length ?? 0) > 0 && <Space wrap size={6}>{t.reply!.examples.map((s) =>
                <Tag key={s} style={{ cursor: "pointer" }} onClick={() => send(s)}>{s}</Tag>)}</Space>}
            </Space>))}
          {ask.isPending && <Typography.Text type="secondary">Thinking…</Typography.Text>}
        </Space>
        <div ref={end} />
      </div>
      <div style={{ borderTop: "1px solid var(--pr-border)", padding: 12, display: "flex", gap: 8 }}>
        <Input.TextArea autoSize={{ minRows: 1, maxRows: 4 }} maxLength={500} value={text} placeholder="e.g. start praclegal"
          onChange={(e) => setText(e.target.value)} aria-label="Ask PracDevOps"
          onPressEnter={(e) => { if (!e.shiftKey) { e.preventDefault(); send(); } }} autoFocus />
        <Button type="primary" icon={<SendOutlined />} loading={ask.isPending} onClick={() => send()} aria-label="Send" />
      </div>
      <RunbookForm open={saving !== null} initial={saving ? { title: saving, request: saving, description: "" } : undefined}
        onClose={() => setSaving(null)} onSaved={() => { setSaving(null); message.success("Saved to Runbooks"); void qc.invalidateQueries({ queryKey: ["runbooks"] }); }} />
    </Drawer>
  );
}
