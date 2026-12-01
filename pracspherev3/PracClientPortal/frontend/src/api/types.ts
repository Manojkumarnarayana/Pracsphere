export type Role = "owner" | "member" | "viewer";
export type FeedState = "ready" | "empty" | "unavailable" | "not_connected";

export interface PartySnap { name: string; legal_name?: string; entity_type: string; primary_identifier: { type: string; value: string } | null }
export interface MyParty {
  party_id: string; role: Role; party: PartySnap; modules: string[];
  can: { upload: boolean; ticket: boolean; service_request: boolean; decide_draft: boolean; invite: boolean; pay: boolean };
}
export interface Me {
  id: string; email: string; display_name: string; mobile: string; preferences: { language?: string; default_party_id?: string | null };
  parties: MyParty[]; terms: { version: number; body: string; accepted: boolean } | null; owners_can_invite: boolean;
  preview: boolean; preview_by: string | null;
  mfa?: { required: boolean; verified: boolean; blocked: boolean };
}
export interface FeedItem {
  id: string; party_id: string; title?: string; status?: string; dates?: Record<string, string | null>; links?: Record<string, string>;
  party_name?: string; [k: string]: unknown;
}
export interface Feed { state: FeedState; items: FeedItem[]; item: FeedItem | null; next_cursor: string | null; fetched_at: string | null;
  can?: Record<string, boolean> }
export interface Card { key: string; title: string; state: FeedState; count: number; next_due: FeedItem | null; latest: FeedItem[]; fetched_at: string | null }
export interface ActionItem { party_id: string; party_name: string; module: string; id: string; kind: "upload" | "review" | "pay" | "reply" | "confirm";
  title: string; label?: string; due: string | null; overdue?: boolean; item_id?: string; request_title?: string }
export interface Announcement { id: string; title: string; body_html: string; priority: "normal" | "high"; publish_from: string | null }
export interface Dashboard { cards: Card[]; announcements: Announcement[]; action_needed: ActionItem[] }
export interface ServiceRequest {
  id: string; number: string; party_id: string; party_name: string; category: string; catalogue_id: string; description: string;
  preferred_date: string | null; status: string; created_at: string; updated_at: string; completed_at: string | null; assigned_to: string;
  pracsupport_ticket_id: string; support_status?: string; support_synced_at?: string | null; support_pending?: boolean;
  messages?: { id: string; author_kind: "client" | "staff"; author_name: string; body: string; created_at: string }[];
}
export interface CatalogueItem { id: string; name: string; description: string; attachments_required: boolean; is_correction: boolean;
  route_to?: string; pracsupport_category?: string; active?: boolean; sort_order?: number }
export interface Notification { id: string; party_id: string; category: string; kind?: string; title: string; link_path: string; created_at: string; read: boolean }
export interface Branding { display_name: string; primary_color: string; support_email: string; support_phone: string; footer_text: string;
  has_logo: boolean; logo_url: string | null; client_sign_in_origin?: string }

export const MODULE_LABEL: Record<string, string> = {
  documents: "Documents", document_requests: "Documents we need", invoices: "Invoices", payments: "Payments",
  filings_roc: "Company filings", filings_gst: "GST returns", filings_tax: "Income tax", matters: "Legal matters", tickets: "Support",
  drafts: "For your review", service_requests: "Requests", announcements: "Announcements",
  filings_tds: "TDS statements", filings_fema: "FEMA filings", licences: "Licences", ip: "Trademarks and IP",  // gap1 P1-03
};
export const label = (s: string | null | undefined) => (s || "").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
