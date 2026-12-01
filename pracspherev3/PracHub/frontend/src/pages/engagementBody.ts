/** The POST /api/engagements body from the New engagement form.
 *  gap1 P2-12 (fresher run D-HUB-1): opened from a client's page the form has no Client field, so antd's validateFields()
 *  leaves `party_id` out and the API answered 422 "party_id: Field required". The page's party id is used then. */
export type EngagementFormValues = {
  party_id?: string; title: string; billing_mode?: string; scope?: string; fee_terms?: string; fee_amount?: number | null;
  owner_user_id?: string; reviewer_user_id?: string; services?: string[];
  start_date?: { format: (f: string) => string } | null; end_date?: { format: (f: string) => string } | null;
};

export function engagementBody(v: EngagementFormValues, partyId?: string) {
  return {
    party_id: partyId || v.party_id, title: v.title, billing_mode: v.billing_mode, scope: v.scope || "", fee_terms: v.fee_terms || "",
    fee_amount: v.fee_amount == null ? null : String(v.fee_amount), owner_user_id: v.owner_user_id || null,
    reviewer_user_id: v.reviewer_user_id || null, services: (v.services || []).map((id: string) => ({ service_id: id })),
    start_date: v.start_date ? v.start_date.format("YYYY-MM-DD") : null, end_date: v.end_date ? v.end_date.format("YYYY-MM-DD") : null,
  };
}
