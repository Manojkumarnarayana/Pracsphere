import { LogoutOutlined } from "@ant-design/icons";
import { Button, Form, Input, Popconfirm, Segmented, message } from "antd";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import Avatar, { personName } from "./Avatar";
import { useThemeMode, type ThemeMode } from "./themeMode";

/**
 * My profile and Account settings, the two pages behind the Account menu (DESIGN.md section 4.3). Every app shows the
 * same pages; the person's account lives in PracAuth, reached through the app's own backend:
 *
 *   GET  /auth/account          who PracAuth says the person is, plus this app's level
 *   POST /auth/password         { current_password, new_password }  (204)
 *   GET  /auth/sessions         { sessions: [...] }
 *   DELETE /auth/sessions/{id}  (204)
 *   POST /auth/logout-all       (204)
 *
 * `api` is the app's own fetch wrapper (base `/api`, Bearer token, refresh). Router-agnostic: the app passes callbacks.
 * Styles: `.pr-account-page` in shell.css.
 */
export type AccountApi = <T = unknown>(path: string, init?: { method?: string; body?: unknown }) => Promise<T>;

/** Where the backend serves each call, when an app's routes differ from the standard ones above. */
export interface AccountPaths {
    account: string;
    password: string;
    sessions: string;
    logoutAll: string;
}

const DEFAULT_PATHS: AccountPaths = { account: "/auth/account", password: "/auth/password", sessions: "/auth/sessions", logoutAll: "/auth/logout-all" };

export interface AccountInfo {
    email: string;
    display_name: string;
    level: string;
    tenant_id?: string;
    status?: string | null;
    email_verified?: boolean;
    mfa_enabled?: boolean;
    must_change_password?: boolean;
    last_login_at?: string | null;
    created_at?: string | null;
}

interface SessionRow {
    id: string;
    current: boolean;
    ip?: string;
    user_agent?: string;
    created_at?: string;
    last_used_at?: string;
}

const cap = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s);
const pad = (n: number) => String(n).padStart(2, "0");
/** DD-MM-YYYY HH:mm, local time. */
export function formatWhen(v?: string | null): string {
    if (!v) return "-";
    const d = new Date(v);
    if (Number.isNaN(d.getTime())) return "-";
    return `${pad(d.getDate())}-${pad(d.getMonth() + 1)}-${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** Browser and system from a user agent, e.g. "Chrome on Windows". */
export function deviceName(ua?: string): string {
    const s = ua ?? "";
    const b = /Edg\//.test(s) ? "Edge" : /OPR\//.test(s) ? "Opera" : /Chrome\//.test(s) ? "Chrome" : /Firefox\//.test(s) ? "Firefox"
        : /Safari\//.test(s) ? "Safari" : "";
    const o = /Windows/.test(s) ? "Windows" : /Android/.test(s) ? "Android" : /iPhone|iPad/.test(s) ? "iOS" : /Mac OS X/.test(s) ? "macOS"
        : /Linux/.test(s) ? "Linux" : "";
    return b && o ? `${b} on ${o}` : b || o || s || "Unknown device";
}

const errText = (e: unknown) => (e instanceof Error && e.message ? e.message : "Something went wrong. Try again.");

function Tag({ tone, children }: { tone: "blue" | "green" | "orange" | "slate"; children: ReactNode }) {
    return <span className={`pr-account-tag pr-account-tag--${tone}`}>{children}</span>;
}

function Section({ title, extra, children }: { title: string; extra?: ReactNode; children: ReactNode }) {
    return (
        <section className="pr-account-page__card">
            <header className="pr-account-page__card-head">
                <h2>{title}</h2>
                {extra}
            </header>
            <div className="pr-account-page__card-body">{children}</div>
        </section>
    );
}

function Head({ title, subtitle, action }: { title: string; subtitle: string; action?: ReactNode }) {
    return (
        <div className="pr-account-page__head">
            <div>
                <h1>{title}</h1>
                <p>{subtitle}</p>
            </div>
            {action}
        </div>
    );
}

function useLoad<T>(load: () => Promise<T>) {
    const [data, setData] = useState<T | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);
    const reload = useCallback(() => {
        setLoading(true);
        setError(null);
        load().then(setData, (e) => setError(errText(e))).finally(() => setLoading(false));
    }, [load]);
    useEffect(reload, [reload]);
    return { data, error, loading, reload };
}

function Problem({ text, onRetry }: { text: string; onRetry: () => void }) {
    return (
        <div className="pr-account-page__problem" role="alert">
            <span>{text}</span>
            <Button size="small" onClick={onRetry}>Try again</Button>
        </div>
    );
}

/** My profile: the person's PracSphere sign-in, read-only (names and e-mail are changed by an administrator in PracAuth). */
export function AccountProfile({ api, appName, onOpenSettings, paths }: { api: AccountApi; appName: string; onOpenSettings?: () => void; paths?: Partial<AccountPaths> }) {
    const path = paths?.account ?? DEFAULT_PATHS.account;
    const load = useCallback(() => api<AccountInfo>(path), [api, path]);
    const { data: a, error, loading, reload } = useLoad(load);
    const name = a ? personName({ display_name: a.display_name, email: a.email }) : "";
    return (
        <div className="pr-account-page">
            <Head title="My profile" subtitle="Your PracSphere sign-in, shared by every PracSphere app."
                action={onOpenSettings && <Button onClick={onOpenSettings}>Account settings</Button>} />
            {error ? <Problem text={error} onRetry={reload} /> : loading || !a ? <div className="pr-account-page__loading" aria-busy>Loading...</div> : (
                <Section title="Profile">
                    <div className="pr-account-page__who">
                        <Avatar name={name} size={56} />
                        <div className="pr-account-page__who-text">
                            <div className="pr-account-page__name">{name}</div>
                            <div className="pr-account-page__email">{a.email}</div>
                        </div>
                        <Tag tone="blue">{cap(a.level)}</Tag>
                    </div>
                    <dl className="pr-account-page__facts">
                        <div><dt>Full name</dt><dd>{name === a.email ? <span className="pr-account-page__muted">Not set</span> : name}</dd></div>
                        <div><dt>E-mail</dt><dd>{a.email} {a.email_verified ? <Tag tone="green">Verified</Tag> : <Tag tone="orange">Not verified</Tag>}</dd></div>
                        <div><dt>Access in {appName}</dt><dd>{cap(a.level)}</dd></div>
                        <div><dt>Two-step sign-in</dt><dd>{a.mfa_enabled ? <Tag tone="green">On</Tag> : <Tag tone="slate">Off</Tag>}</dd></div>
                        <div><dt>Last sign-in</dt><dd>{formatWhen(a.last_login_at)}</dd></div>
                        <div><dt>Account created</dt><dd>{formatWhen(a.created_at)}</dd></div>
                    </dl>
                    <p className="pr-account-page__note">
                        Your name and e-mail come from PracSphere sign-in (PracAuth). To change them, ask your administrator.
                    </p>
                </Section>
            )}
        </div>
    );
}

/** Account settings: change password, theme, signed-in devices, sign out everywhere. */
export function AccountSettings({ api, onOpenProfile, onSignOut, paths }: { api: AccountApi; onOpenProfile?: () => void; onSignOut: () => void; paths?: Partial<AccountPaths> }) {
    const P = { ...DEFAULT_PATHS, ...paths };
    const [msg, holder] = message.useMessage();
    const themeMode = useThemeMode();
    const [form] = Form.useForm<{ current_password: string; new_password: string; again: string }>();
    const [saving, setSaving] = useState(false);
    const [ending, setEnding] = useState<string | null>(null);
    const [leaving, setLeaving] = useState(false);
    const load = useCallback(() => api<{ sessions: SessionRow[] }>(P.sessions), [api, P.sessions]);
    const sessions = useLoad(load);

    async function changePassword(v: { current_password: string; new_password: string }) {
        setSaving(true);
        try {
            await api(P.password, { method: "POST", body: { current_password: v.current_password, new_password: v.new_password } });
            form.resetFields();
            void msg.success("Password changed. Other devices signed in with the old password are signed out.");
            sessions.reload();
        } catch (e) {
            void msg.error(errText(e));
        } finally {
            setSaving(false);
        }
    }

    async function endSession(id: string) {
        setEnding(id);
        try {
            await api(`${P.sessions}/${encodeURIComponent(id)}`, { method: "DELETE" });
            void msg.success("That device is signed out.");
            sessions.reload();
        } catch (e) {
            void msg.error(errText(e));
        } finally {
            setEnding(null);
        }
    }

    async function everywhere() {
        setLeaving(true);
        try {
            await api(P.logoutAll, { method: "POST" });
        } catch {
            /* signing out here anyway */
        }
        onSignOut();
    }

    const rows = sessions.data?.sessions ?? [];
    return (
        <div className="pr-account-page">
            {holder}
            <Head title="Account settings" subtitle="Your PracSphere sign-in: the password and devices apply to every PracSphere app."
                action={onOpenProfile && <Button onClick={onOpenProfile}>My profile</Button>} />

            <Section title="Change password">
                <Form form={form} layout="vertical" style={{ maxWidth: 420 }} requiredMark={false} onFinish={(v) => void changePassword(v)}>
                    <Form.Item name="current_password" label="Current password" rules={[{ required: true, message: "Enter your current password" }]}>
                        <Input.Password autoComplete="current-password" />
                    </Form.Item>
                    <Form.Item name="new_password" label="New password" extra="At least 12 characters."
                        rules={[{ required: true, message: "Enter a new password" }, { min: 12, message: "At least 12 characters" }]}>
                        <Input.Password autoComplete="new-password" />
                    </Form.Item>
                    <Form.Item name="again" label="New password again" dependencies={["new_password"]}
                        rules={[{ required: true, message: "Enter the new password again" },
                            ({ getFieldValue }) => ({
                                validator: (_, v) => (!v || v === getFieldValue("new_password") ? Promise.resolve() : Promise.reject(new Error("The two passwords do not match"))),
                            })]}>
                        <Input.Password autoComplete="new-password" />
                    </Form.Item>
                    <Button type="primary" htmlType="submit" loading={saving}>Change password</Button>
                </Form>
            </Section>

            {themeMode && (
                <Section title="Appearance">
                    <div className="pr-account-page__row">
                        <span>Theme</span>
                        <Segmented<ThemeMode> value={themeMode.mode} onChange={themeMode.setMode}
                            options={[{ value: "light", label: "Light" }, { value: "dark", label: "Dark" }, { value: "system", label: "System" }]} />
                        <span className="pr-account-page__muted">System follows your computer's setting. Kept on this browser.</span>
                    </div>
                </Section>
            )}

            <Section title="Signed-in devices"
                extra={
                    <Popconfirm title="Sign out on every device, this one included?" okText="Sign out everywhere" onConfirm={() => void everywhere()}>
                        <Button danger icon={<LogoutOutlined />} loading={leaving}>Sign out everywhere</Button>
                    </Popconfirm>
                }>
                {/* A short list of the person's own devices, not a data table (DESIGN.md section 6 exceptions); personal data, so no export. */}
                {sessions.error ? <Problem text={sessions.error} onRetry={sessions.reload} /> : sessions.loading && !rows.length ? (
                    <div className="pr-account-page__loading" aria-busy>Loading...</div>
                ) : (
                    <ul className="pr-account-page__devices">
                        {rows.map((r) => (
                            <li key={r.id}>
                                <div>
                                    <div className="pr-account-page__device">{deviceName(r.user_agent)} {r.current && <Tag tone="green">This device</Tag>}</div>
                                    <div className="pr-account-page__muted">
                                        {r.ip || "IP not known"} · signed in {formatWhen(r.created_at)} · last used {formatWhen(r.last_used_at)}
                                    </div>
                                </div>
                                {!r.current && (
                                    <Popconfirm title="Sign out this device?" okText="Sign out" onConfirm={() => void endSession(r.id)}>
                                        <Button size="small" danger loading={ending === r.id}>Sign out</Button>
                                    </Popconfirm>
                                )}
                            </li>
                        ))}
                        {!rows.length && <li className="pr-account-page__muted">No other devices.</li>}
                    </ul>
                )}
            </Section>
        </div>
    );
}
