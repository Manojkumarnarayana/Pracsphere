# Project Summary

PracMDOCR: local OCR service of the pracSI suite (PracSphere v3). Lives in `D:\pracspherev3\pracSI\pracMDOCR`.

- Backend: Python 3.13, FastAPI, SQLAlchemy 2 (sync), Pydantic v2, Alembic, PostgreSQL 16; API port **8370**,
  worker health **8372** (planned), Docker DB **6371**.
- Frontend: Vite + React 19 + TypeScript + Ant Design 6 + TanStack Query; dev port **5371**, Docker web **5370**.
- Auth: PracAuth only, grant `app:pracmdocr:<admin|manager|member|viewer>`; service callers use `X-Prac-Service-Key` scope `ocr`.
- Parties: PracHub `party_id`. PII values: pracAI vault (`pii:<uuid>` here). AI extraction: pracAI `/api/extract`.

Core idea: file -> job (data_class, purpose, party_ids, retention) -> checklist of 9 steps run by a DB-queue worker
(text layer via pypdfium2, else Tesseract 5 OCR -> Markdown -> classify -> rule-based fields with Indian validators
-> vault tokens -> human review when unsure -> webhook to the caller). Corrections feed rule suggestions that an
admin promotes.

Out of scope: external OCR/AI providers, handwriting, signature/DSC checks, business records, PDF passwords, PyMuPDF.

State at 2026-10-30: spec v0.1, docs, mockscreens (11 screens + PNGs) and the `_apptemplate` scaffold with this
app's identity. No OCR feature built. Details: `03-status-and-known-gaps.md`.
