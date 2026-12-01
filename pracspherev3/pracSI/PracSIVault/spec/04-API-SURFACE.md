# 04 API surface

All under `/api`. People: PracAuth bearer, grant `app:pracsivault:<level>`. Services: `X-Prac-Service-Key`
(+ `X-Prac-Tenant`). Errors: `{"detail": {"code", "message"}}`.

## 1 Items (people)
| Route | Level | Permission |
|---|---|---|
| GET /items (q, kind, party_id, link_type, portal, status) | viewer | any |
| POST /items | member | - |
| GET /items/{id} | viewer | any (grants listed only with share) |
| PATCH /items/{id} | member | edit |
| POST /items/{id}/archive | member | edit (toggles) |
| POST /items/{id}/reveal {reason, fields?} | member | view |
| GET /items/{id}/history | viewer | any |
| GET /parties/{party_id}/items | viewer | any |
| GET /parties/search?q= | viewer | proxies PracHub |
| GET /summary | viewer | - |

## 2 Sharing
| POST /items/{id}/grants | member | share |
| DELETE /items/{id}/grants/{grant_id} | member | share |

## 3 Documents
| POST /items/{id}/document (multipart) | member | edit |
| GET /items/{id}/document?reason= | member | view |

## 4 Approvals and activity (people)
| GET /approvals?status= | member | approver rule APR-02 |
| POST /approvals/{id}/approve, /deny {note} | member | approver rule |
| GET /agent/activity?mine= | member | items the person can see, or done for them |
| POST /agent/requests/{id}/cancel | member | the person, or an approver |

## 5 PracAgent and executor (services)
| Route | Scope |
|---|---|
| GET /agent/items?on_behalf_of=&party_id=&portal= | agent |
| POST /agent/requests {item_id, on_behalf_of, action, purpose, task_ref, party_id, note} → `lease` when allowed | agent |
| GET /agent/requests/{id} → `lease` once after approval | agent |
| POST /agent/requests/{id}/result {ok, summary, outputs} | agent |
| POST /agent/leases/redeem {lease} → `secret`; AGT-05 bounded PracAuth person/level recheck before release; 403 person_revoked/access_changed closes lease, 422 unknown_person closes lease, 503 pracauth_unavailable preserves retry | redeem |

## 5a Executor fill for a person (service scope `fill`, pracBrowser desktop; EXE-01..06)
| Route | Scope |
|---|---|
| GET /executor/items?on_behalf_of=&party_id=&portal=&host= → items (metadata, masks) | fill |
| POST /executor/fill {item_id, on_behalf_of, executor, portal_host, party_id?, purpose} → `{item_id, portal, public, secret}` (`no-store`) | fill |

## 6 People
| GET /people?include_inactive= | member |
| POST /people/{pracauth_user_id}/offboard {reason} | manager |
| POST /people/{pracauth_user_id}/reactivate | manager |

## 7 PII tokens (services, scope `vault`)
POST /vault/tokens {items:[{type, value, purpose, party_id, source_app, source_ref}]} → {items:[{token, masked}]};
POST /vault/reveal {token, purpose, reason, user, job_ref} → {token, value}; POST /vault/tokens/release {tokens}; POST /vault/masks {tokens} → {items: [{token, type, masked}]} (no value, 2026-11-03).

Platform routes from the template: /health, /manifest, /auth/*, /audit, /launcher.

## CLT routes (2026-11-06)
The implemented request/response and authorisation table in [docs/client-access.md](../docs/client-access.md) covers `/api/client-access/me`, `/people`, `/check`, `/{party_id}/assignments` (GET/PUT/DELETE), `/resolve`, `/migrate-public`, and `/api/parties/{party_id}/records`. Machine-only PII API calls are now refused; service scope plus fresh person required. Full responses no-store, class personal_sensitive, controlled business-field allowlist.
