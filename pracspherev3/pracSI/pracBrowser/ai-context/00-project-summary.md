# Project Summary

PracBrowser (pracSI suite, PracSphere v3), `D:\pracspherev3\pracSI\pracBrowser`: two parts on one backend, a lightweight
desktop browser for government sites (planned, built separately, stack pending Sai) and the headless job service
(first slice built 2026-10-30).

- Backend: Python 3.13, FastAPI, SQLAlchemy 2 (sync), Pydantic v2, Alembic, PostgreSQL 16; API **8380**, worker
  process `app.worker` (planned health **8382**).
- Browser engine: Playwright for Python + Chromium, driven by the worker.
- Frontend: Vite + React 19 + TypeScript + Ant Design 6; dev **5381**, Docker web **5380**; DB **6381**.
- Auth: PracAuth only, grant `app:pracbrowser:<admin|manager|member|viewer>`; callers use `X-Prac-Service-Key` scope `jobs`.

Core idea: unattended, read-mostly portal jobs (MCA master data / director details / SRN status, GST return status and
GSTR-2B, Income Tax 26AS and intimations, TRACES, bank statements where allowed) from the UI, schedules or other apps;
results by webhook; files kept (PracVault later). Sessions are created once by a person through the live view and
stored encrypted (MultiFernet), revocable; no passwords. Captcha / OTP / session expiry -> `waiting_for_human` -> the
person finishes it in the live view.

Out of scope: write actions (filing, submit, pay, DSC) -> pracAgentChromeEX; captcha solving (pracCaptha not used);
evasion. The desktop shell is planned separately (Q-01).

State at 2026-10-30: headless job service first slice built and tested against the local mock portal (see 03).
