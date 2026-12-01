"""PracSphere client portal hooks (decision D-PCP-1).

PracClientPortal reads a client's tickets from here and forwards their new tickets, replies, close and reopen; PracSupport
sends `ticket.status_changed` / `ticket.replied` to PracHub so the portal's inbox and mirrored service requests follow.
Everything is off until configured (PRACSPHERE_SERVICE_KEYS, PRACHUB_URL + PRACHUB_SERVICE_KEY).
"""
