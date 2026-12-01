/** Round power button (green = on, red = off) for one app's Docker stack, shown at the top of its home tile. PracHub forwards the click to
 * PracDevOps (routers/app_power.py); only PracDevOps admins see the switches. */
import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { LoadingOutlined, PoweroffOutlined } from "@ant-design/icons";
import { App, Button, Popconfirm, Tooltip } from "antd";
import { api } from "../api/client";
import { errorText } from "./common";

export interface AppPower { state: string; on: boolean; can_switch: boolean; reason: string }
export interface AppPowerOut { enabled: boolean; reason?: string; items: Record<string, AppPower> }

type Pending = Record<string, { action: "start" | "stop"; since: number }>;
const GIVE_UP_MS = 3 * 60 * 1000;

const STATE_TEXT: Record<string, string> = {
  healthy: "Running", degraded: "Running with problems (see PracDevOps)", starting: "Starting",
  stopped: "Stopped", shut_down: "Shut down while idle; switch on to start it",
};

/** One query for all tiles; polls fast while a switch is waiting for its app to settle. */
export function useAppPower(enabled: boolean) {
  const qc = useQueryClient();
  const { message } = App.useApp();
  const [pending, setPending] = useState<Pending>({});
  const busy = Object.keys(pending).length > 0;
  const q = useQuery({
    queryKey: ["app-power"], queryFn: () => api<AppPowerOut>("/app-power"), enabled, retry: false,
    refetchInterval: busy ? 3000 : 30000,
  });
  const prev = useRef(q.data);

  useEffect(() => {
    if (!q.data || q.data === prev.current) return;
    prev.current = q.data;
    const now = Date.now();
    const done = Object.entries(pending).filter(([key, p]) => {
      const it = q.data!.items[key];
      if (now - p.since > GIVE_UP_MS) return true;
      if (!it) return false;
      return p.action === "start" ? it.on && it.state !== "starting" : !it.on;
    });
    if (!done.length) return;
    setPending((cur) => { const n = { ...cur }; done.forEach(([k]) => delete n[k]); return n; });
    qc.invalidateQueries({ queryKey: ["catalogue"] });
  }, [q.data, pending, qc]);

  const act = async (key: string, name: string, action: "start" | "stop") => {
    setPending((cur) => ({ ...cur, [key]: { action, since: Date.now() } }));
    try {
      await api(`/app-power/${encodeURIComponent(key)}/${action}`, { method: "POST" });
      message.success(action === "start" ? `Switching on ${name}` : `Switching off ${name}`);
      qc.invalidateQueries({ queryKey: ["app-power"] });
    } catch (e) {
      message.error(errorText(e));
      setPending((cur) => { const n = { ...cur }; delete n[key]; return n; });
    }
  };

  return { data: q.data, error: q.error, pending, act };
}

/** True when PracDevOps reports the app as off (or it is being switched off); false when unknown. Greys out its tile. */
export function appIsOff(power: ReturnType<typeof useAppPower>, appKey: string): boolean {
  const key = appKey.toLowerCase();
  const it = power.data?.enabled ? power.data.items[key] : undefined;
  if (!it) return false;
  const waiting = power.pending[key];
  return waiting ? waiting.action === "stop" : !it.on;
}

export default function AppPowerSwitch({ appKey, name, power }: {
  appKey: string; name: string; power: ReturnType<typeof useAppPower>;
}) {
  const it = power.data?.items[appKey.toLowerCase()];
  if (!power.data?.enabled || !it) return null;
  const waiting = power.pending[appKey.toLowerCase()];
  const loading = !!waiting || it.state === "starting";
  const tip = !it.can_switch ? it.reason : waiting ? (waiting.action === "start" ? "Switching on" : "Switching off")
    : STATE_TEXT[it.state] || it.state;
  return (
    // Stops the click (and the confirm popup's clicks, which bubble through React) from opening the app.
    <span onClick={(e) => e.stopPropagation()} onContextMenu={(e) => e.stopPropagation()}>
      <Popconfirm title={`Switch off ${name}?`} okText="Switch off" okButtonProps={{ danger: true }}
        description={<>Anyone using it is cut off. It stays off until someone switches it on here or in PracDevOps.</>}
        disabled={!it.on || !it.can_switch || loading} onConfirm={() => void power.act(appKey.toLowerCase(), name, "stop")}>
        <Tooltip title={tip}>
          {(() => {
            const on = waiting ? waiting.action === "start" : it.on;
            const tone = on ? "var(--pr-green)" : "var(--pr-red)";
            return (
              <Button shape="circle" size="small" disabled={!it.can_switch || loading} data-testid={`power-${appKey.toLowerCase()}`}
                aria-label={`${name} is ${on ? "on" : "off"}; ${on ? "switch off" : "switch on"}`} aria-pressed={on}
                icon={loading ? <LoadingOutlined /> : <PoweroffOutlined style={{ fontSize: 14 }} />}
                style={{ background: tone, borderColor: tone, color: "var(--pr-surface)", opacity: !it.can_switch ? 0.5 : 1 }}
                onClick={() => { if (!it.on && !loading) void power.act(appKey.toLowerCase(), name, "start"); }} />
            );
          })()}
        </Tooltip>
      </Popconfirm>
    </span>
  );
}
