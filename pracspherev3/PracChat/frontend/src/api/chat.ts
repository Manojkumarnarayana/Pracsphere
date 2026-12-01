/** PracChat API shapes, query keys and the live-update loop. */
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { api, getToken } from "./client";

export interface Person { id: string; name: string; email: string; department?: string; designation?: string; status_message?: string }
export interface Presence {
  state: "out" | "engaged" | "collab" | "in_meeting" | "dnd" | "lunch" | "break" | "leave";
  checked_in: boolean; checked_in_at: string | null; activity: string; activity_label: string; activity_until: string | null;
  away: boolean; remote_work: boolean; status_message: string;
}
export interface PersonFull extends Person { level: string; presence: Presence; last_seen_at: string | null; is_me?: boolean }
export interface Me extends PersonFull { badges: { unread_conversations: number; mentions: number; thread_replies: number } }

export type ConvKind = "direct" | "group" | "channel" | "bot";
export interface Conversation {
  id: string; kind: ConvKind; name: string; title: string; description: string; scope: string; department: string;
  archived: boolean; member_count: number; is_member: boolean; role: string | null; pinned: boolean; muted: boolean;
  hidden: boolean; unread: number; mentions: number; last_message_at: string | null; created_at: string | null;
  last_message: { text: string; sender: Person | null; at: string } | null; peer: Person | null;
}
export interface ConversationDetail extends Conversation {
  members: (Person & { role: string; joined_at: string })[]; can_manage: boolean; pin_count: number; created_by: Person | null;
}
export interface ChatFile { id: string; name: string; mime: string; size: number; created_at: string; conversation_id: string | null; url: string }
export interface Reaction { emoji: string; count: number; mine: boolean; people: string[] }
export interface Message {
  id: string; conversation_id: string; seq: number; kind: "text" | "file" | "system" | "meeting" | "bot"; text: string;
  deleted: boolean; sender: Person | null; created_at: string; edited_at: string | null; parent_id: string | null;
  reply_count: number; last_reply_at: string | null; quote: { id: string; text: string; deleted: boolean; sender: Person | null } | null;
  forwarded_from: string; mentions: string[]; meta: Record<string, any>; files: ChatFile[]; reactions: Reaction[];
  starred: boolean; star_category: string | null; pinned: boolean; pinned_by: Person | null; pinned_at: string | null; mentioned_people: Record<string, string>;
  pinned_until: string | null; thread_closed_at: string | null; thread_closed_by: Person | null;
  conversation?: { id: string; title: string; kind: ConvKind; name: string } | null;
  unread_replies?: number; reason?: string;
}
export interface Meeting {
  id: string; title: string; description: string; start_at: string; end_at: string; status: "scheduled" | "live" | "ended" | "cancelled";
  organiser: Person | null; is_organiser: boolean; conversation_id: string | null; started_at: string | null; ended_at: string | null;
  my_response: string | null; joined: boolean;
  participants: (Person & { response: string; in_meeting: boolean; joined_at: string | null })[];
}
export interface Reminder {
  id: string; note: string; remind_at: string; sent_at: string | null; created_at: string; message_id: string | null;
  message: { id: string; text: string; deleted: boolean; conversation_id: string; conversation_title: string } | null;
}
export interface Scheduled {
  id: string; conversation_id: string; text: string; send_at: string; created_at: string; sent_message_id: string | null;
  failed: string; status: "scheduled" | "sent" | "failed"; conversation: { id: string; title: string; kind: ConvKind } | null;
}
export interface Note { id: string; title: string; body: string; color: string; pinned: boolean; created_at: string; updated_at: string }

export const keys = {
  me: ["me"] as const,
  convs: (section: string) => ["convs", section] as const,
  conv: (id: string) => ["conv", id] as const,
  messages: (id: string) => ["messages", id] as const,
  thread: (id: string) => ["thread", id] as const,
  pins: (id: string) => ["pins", id] as const,
  people: ["people"] as const,
  board: (dept: string) => ["board", dept] as const,
  meetings: ["meetings"] as const,
  notes: ["notes"] as const,
  files: ["files"] as const,
  threads: ["threads"] as const,
  mentions: ["mentions"] as const,
  starred: ["starred"] as const,
  channels: ["channels"] as const,
  reminders: ["reminders"] as const,
  scheduled: ["scheduled"] as const,
};

export const post = <T = any>(path: string, body?: unknown) => api<T>(path, { method: "POST", body: body ?? {} });
export const patch = <T = any>(path: string, body: unknown) => api<T>(path, { method: "PATCH", body });
export const del = <T = any>(path: string) => api<T>(path, { method: "DELETE" });

/** Uploads one file (multipart) and returns it; attach its id to the next message. */
export async function upload(file: File, conversationId?: string): Promise<ChatFile> {
  const fd = new FormData();
  fd.append("file", file);
  if (conversationId) fd.append("conversation_id", conversationId);
  const res = await fetch("/api/files", { method: "POST", body: fd, headers: { Authorization: `Bearer ${getToken() ?? ""}` } });
  if (!res.ok) {
    let msg = "Upload failed";
    try { const d = await res.json(); msg = d?.detail?.message || msg; } catch { /* not json */ }
    throw new Error(msg);
  }
  return res.json();
}

/** Fetches a file with the session token and opens or saves it. */
export async function openFile(f: { url: string; name: string }, inline = false) {
  const res = await api<Response>(f.url.replace(/^\/api/, "") + (inline ? "?inline=true" : ""), { raw: true });
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  if (inline) window.open(url, "_blank", "noopener");
  else {
    const a = document.createElement("a");
    a.href = url;
    a.download = f.name;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** Long-polls GET /api/updates and refreshes whatever the changes name. One loop per signed-in tab. */
export function useLiveUpdates(enabled: boolean) {
  const qc = useQueryClient();
  useEffect(() => {
    if (!enabled) return;
    let stop = false;
    let cursor = -1;
    const ctl = new AbortController();
    (async () => {
      while (!stop) {
        try {
          const r = await api<{ cursor: number; changes: { topic: string; conversation_id: string | null; ref: string }[] }>(
            `/updates?after=${cursor}&wait=${cursor < 0 ? 0 : 25}`, { signal: ctl.signal });
          const first = cursor < 0;
          cursor = r.cursor;
          if (first || !r.changes.length) continue;
          const topics = new Set(r.changes.map((c) => c.topic));
          for (const c of r.changes) {
            if (c.conversation_id) {
              void qc.invalidateQueries({ queryKey: keys.messages(c.conversation_id) });
              void qc.invalidateQueries({ queryKey: keys.conv(c.conversation_id) });
              void qc.invalidateQueries({ queryKey: keys.pins(c.conversation_id) });
              void qc.invalidateQueries({ queryKey: ["thread"] });
            }
          }
          void qc.invalidateQueries({ queryKey: ["convs"] });
          void qc.invalidateQueries({ queryKey: keys.me });
          void qc.invalidateQueries({ queryKey: keys.threads });
          void qc.invalidateQueries({ queryKey: keys.mentions });
          if (topics.has("presence") || topics.has("meeting")) {
            void qc.invalidateQueries({ queryKey: ["board"] });
            void qc.invalidateQueries({ queryKey: keys.people });
            void qc.invalidateQueries({ queryKey: keys.meetings });
          }
          if (topics.has("me")) {
            void qc.invalidateQueries({ queryKey: keys.notes });
            void qc.invalidateQueries({ queryKey: keys.starred });
            void qc.invalidateQueries({ queryKey: keys.reminders });
            void qc.invalidateQueries({ queryKey: keys.scheduled });
          }
          if (topics.has("message")) void qc.invalidateQueries({ queryKey: keys.files });
        } catch {
          if (stop) return;
          await new Promise((res) => setTimeout(res, 5000));
        }
      }
    })();
    return () => { stop = true; ctl.abort(); };
  }, [enabled, qc]);
}
