import { Alert, Typography } from "antd";

/** Placeholder for a screen that is specified and mocked but not built (see pracAI/mockscreens). */
export default function Planned({ title, reqs }: { title: string; reqs: string }) {
  return (
    <div>
      <Typography.Title level={3}>{title}</Typography.Title>
      <Alert type="info" showIcon title="Planned"
        description={`This screen is specified (${reqs}) and mocked in mockscreens/, but not built yet.`} />
    </div>
  );
}
