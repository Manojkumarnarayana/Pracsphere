/** Create a channel: name, title, description, who can see it (organization, team, private) and first members. */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Form, Input, Modal, Radio, Select } from "antd";

import { api } from "../api/client";
import { post, type Conversation } from "../api/chat";
import { atLeast, useAuth } from "../auth";
import { PeoplePicker } from "../components/common";

export default function NewChannel({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (id: string) => void }) {
  const { user } = useAuth();
  const { message } = App.useApp();
  const qc = useQueryClient();
  const [form] = Form.useForm();
  const scope = Form.useWatch("scope", form);
  const depts = useQuery({ queryKey: ["departments"], queryFn: () => api<{ items: { name: string; members: number }[] }>("/departments"), enabled: open });
  const submit = async () => {
    const v = await form.validateFields();
    try {
      const c = await post<Conversation>("/channels", { ...v, member_ids: v.member_ids ?? [] });
      void qc.invalidateQueries({ queryKey: ["convs"] });
      void qc.invalidateQueries({ queryKey: ["channels"] });
      form.resetFields();
      message.success(`#${c.name} created`);
      onCreated(c.id);
    } catch (e) { message.error((e as Error).message); }
  };
  return (
    <Modal open={open} title="New channel" onCancel={onClose} onOk={() => void submit()} okText="Create channel" destroyOnHidden>
      <Form form={form} layout="vertical" initialValues={{ scope: "private" }}>
        <Form.Item name="scope" label="Channel level">
          <Radio.Group options={[
            { value: "private", label: "Personal: members join on invite" },
            { value: "team", label: "Team: one department" },
            { value: "organization", label: "Organization: everyone", disabled: !atLeast(user, "manager") },
          ]} />
        </Form.Item>
        <Form.Item name="name" label="Channel name" rules={[{ required: true, message: "Give the channel a name" }]}
                   extra={'Your channel name cannot have < > " | @ #'}>
          <Input autoFocus prefix="#" maxLength={80} placeholder="e.g. ROC Filings" />
        </Form.Item>
        <Form.Item name="title" label="Title"><Input maxLength={120} placeholder="Shown at the top of the channel (optional)" /></Form.Item>
        <Form.Item name="description" label="Description"><Input.TextArea maxLength={2000} autoSize={{ minRows: 2 }} placeholder="What is this channel for?" /></Form.Item>
        {scope === "team" && (
          <Form.Item name="department" label="Department" rules={[{ required: true, message: "Pick a department" }]}>
            <Select options={(depts.data?.items ?? []).map((d) => ({ value: d.name, label: `${d.name} (${d.members})` }))} />
          </Form.Item>
        )}
        {scope !== "organization" && (
          <Form.Item name="member_ids" label="Members">
            <PeoplePickerField />
          </Form.Item>
        )}
      </Form>
    </Modal>
  );
}

function PeoplePickerField({ value, onChange }: { value?: string[]; onChange?: (v: string[]) => void }) {
  return <PeoplePicker value={value ?? []} onChange={(v) => onChange?.(v)} />;
}
