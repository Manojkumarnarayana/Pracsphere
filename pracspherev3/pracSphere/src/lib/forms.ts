/**
 * Form submission layer.
 *
 * Every marketing form posts to `/api/leads`, which validates the payload and
 * forwards it to the destination configured by `LEADS_WEBHOOK_URL` (server
 * only). Until that is configured the endpoint responds with 503 and the form
 * shows an honest "not sent" message rather than a fake success state.
 */
export type LeadKind = "demo" | "contact" | "trial";

export type LeadPayload = {
  kind: LeadKind;
  name: string;
  email: string;
  phone?: string;
  company?: string;
  companySize?: string;
  industry?: string;
  currentTools?: string;
  message?: string;
  topic?: string;
  plan?: string;
  /** Honeypot; must be empty. */
  website?: string;
  source?: string;
};

export type SubmitResult = { ok: true } | { ok: false; error: string; configured: boolean };

export async function submitLead(payload: LeadPayload): Promise<SubmitResult> {
  try {
    const res = await fetch("/api/leads", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) return { ok: true };
    const data = (await res.json().catch(() => ({}))) as { error?: string; configured?: boolean };
    return {
      ok: false,
      error: data.error ?? "Something went wrong. Please try again.",
      configured: data.configured ?? true,
    };
  } catch {
    return { ok: false, error: "We couldn't reach the server. Check your connection and try again.", configured: true };
  }
}

export const companySizes = ["1–5", "6–20", "21–50", "51–200", "200+"];

export const industries = [
  "Chartered Accountancy",
  "Cost Accountancy",
  "Company Secretarial",
  "Tax consulting",
  "Accounting / bookkeeping",
  "Legal",
  "Compliance",
  "Consulting",
  "Outsourcing",
  "Other professional services",
];

export const contactTopics = [
  { value: "sales", label: "Sales and pricing" },
  { value: "enterprise", label: "Enterprise" },
  { value: "support", label: "Support" },
  { value: "partnership", label: "Partnerships" },
  { value: "other", label: "Something else" },
];

export function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value.trim());
}

export function isValidPhone(value: string): boolean {
  const digits = value.replace(/[^\d]/g, "");
  return digits.length >= 8 && digits.length <= 15;
}
