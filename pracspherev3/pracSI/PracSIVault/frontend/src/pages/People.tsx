import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, Input, Table } from "antd";
import dayjs from "dayjs";

import { ApiError } from "../api/client";
import { offboard, people, type Person, reactivate } from "../api/vault";
import { useAuth } from "../auth";
import { Loaded } from "../components/Loaded";
import { PageHeader, SectionCard, StatusTag } from "../components/ui";

export default function People() {
  const { modal, message } = App.useApp();
  const { user } = useAuth();
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["people", "all"], queryFn: () => people(true) });
  const done = () => { qc.invalidateQueries({ queryKey: ["people"] }); qc.invalidateQueries({ queryKey: ["items"] }); };
  const off = useMutation({ mutationFn: ({ uid, reason }: { uid: string; reason: string }) => offboard(uid, reason),
    onSuccess: (r) => { done(); modal.success({ title: "Access removed", content: (
      <>
        <p>{r.grants_revoked} shares removed, {r.agent_requests_cancelled} PracAgent requests stopped, {r.flagged_for_rotation} passwords flagged for change.</p>
        <p>{r.note}</p>
      </>) }); },
    onError: (e: ApiError) => message.error(e.message) });
  const back = useMutation({ mutationFn: reactivate, onSuccess: done, onError: (e: ApiError) => message.error(e.message) });

  const ask = (p: Person) => {
    let reason = "";
    modal.confirm({ title: `Remove all vault access for ${p.display_name}?`, okText: "Remove access", okButtonProps: { danger: true },
      content: (<>
        <p>Takes effect immediately: every share is removed, PracAgent work for them stops, and every password they could see is flagged for change.</p>
        <Input placeholder="Reason, e.g. resigned 31 Oct" onChange={(e) => { reason = e.target.value; }} />
      </>),
      onOk: () => reason.trim().length < 3 ? Promise.reject(message.error("A reason is required")) : off.mutateAsync({ uid: p.pracauth_user_id, reason }) });
  };

  return (
    <>
      <PageHeader title="People" subtitle="Everyone who has signed in to PracSIVault. Use this when someone leaves or changes role." />
      <SectionCard flush>
        <Loaded query={list}>
          {(d) => <Table rowKey="pracauth_user_id" dataSource={d} pagination={false} columns={[
            { title: "Name", dataIndex: "display_name" },
            { title: "Email", dataIndex: "email" },
            { title: "Level", dataIndex: "level" },
            { title: "Last seen", dataIndex: "last_seen_at", render: (v: string | null) => v ? dayjs(v).format("DD MMM YYYY") : "-" },
            { title: "Status", dataIndex: "is_active", render: (a: boolean) => <StatusTag status={a ? "active" : "revoked"} tone={a ? "green" : "red"} /> },
            { title: "", key: "x", render: (_: unknown, p: Person) => p.email === user?.email ? null : p.is_active
              ? <Button danger size="small" onClick={() => ask(p)}>Remove access</Button>
              : <Button size="small" onClick={() => back.mutate(p.pracauth_user_id)}>Restore sign-in</Button> },
          ]} />}
        </Loaded>
      </SectionCard>
    </>
  );
}
