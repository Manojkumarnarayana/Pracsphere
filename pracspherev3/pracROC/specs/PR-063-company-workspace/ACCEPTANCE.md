# PR-063-company-workspace — ACCEPTANCE.md

## 1. Purpose

Acceptance criteria for **PR-063 — Company Workspace (Phase 1)**. The batch is complete only when a person has observed every criterion and filled in the sign-off table.

## 2. Acceptance Status

**Status:** ⬜ NOT ACCEPTED

The automated runs recorded in [TESTING.md](TESTING.md) passed on 2026-10-09. They are evidence for review, not acceptance.

## 3. Criteria

| # | Criterion | Observed |
| --- | --- | --- |
| 1 | On Entities, **Open** on a company shows the company sidebar and header; the firm sidebar is gone | ⬜ |
| 2 | **Exit company** returns to the company list with the firm sidebar | ⬜ |
| 3 | **Switch company** opens another company at its last section | ⬜ |
| 4 | Refreshing on any section, Masters tab or opened record shows the same place | ⬜ |
| 5 | Closing the browser and reopening the company resumes the last section; the same works on a second computer for the same user | ⬜ |
| 6 | Tabs for sections and records survive refresh; closing the active tab moves to its neighbour | ⬜ |
| 7 | Focus mode hides everything except the header and the page; Esc leaves it; it is remembered | ⬜ |
| 8 | Ctrl+K jumps to a section, a Masters tab, another company and exit | ⬜ |
| 9 | In Edit Company Master, Ctrl+S saves; changing a field then clicking a sidebar link asks before leaving | ⬜ |
| 10 | Clicking a meeting inside the Meetings section keeps the company sidebar | ⬜ |
| 11 | Meetings, Annual Filing, Compliance and Documents show only this company's rows | ⬜ |
| 12 | An old `#entities/<id>` link lands in the workspace | ⬜ |
| 13 | A second user does not see the first user's tabs or focus mode | ⬜ |

## 4. Sign-off

| Role | Name | Date | Result |
| --- | --- | --- | --- |
| Product owner | | | |
| Compliance reviewer | | | |
| Engineering | | | |

## Related

- [REQUIREMENTS.md](REQUIREMENTS.md), [TESTING.md](TESTING.md)

_Last reviewed: 2026-10-09 (static review of the working tree)._
