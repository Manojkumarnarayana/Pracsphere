"""GST portal sessions, one per GSTIN, kept by the PracGST API process.

How a session starts (the OPTOTAX pattern): the runner opens the portal home page, clicks Login, types the username and
password, and if the portal shows a CAPTCHA it photographs the CAPTCHA and stops. PracGST shows that picture in its
"GSTN portal access" box, the user types what they read, and the runner continues. If the portal then asks for the
sign-in OTP, the same box asks the user for it. Once the portal dashboard appears the session is "active" and every
fetch reuses it until the portal or the idle limit ends it.

PracGST never reads CAPTCHAs itself, never solves them by any service, and never stores OTPs.
Passwords are used only for the moment of signing in; saving one is a separate, explicit choice (credentials.py).

All Playwright work runs on one background event loop (`_Loop`); the API's worker threads hand coroutines to it.
"""
from __future__ import annotations

import asyncio
import os
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Coroutine

from . import parse, portal_map as M
from .driver import PortalDriver, SessionExpired, StepFailed

STATES = ("captcha", "otp", "active", "expired", "error", "signed_out")


class SessionRequired(Exception):
    """No live portal session for this GSTIN; the user has to sign in (API answers 409 gstn_session_required)."""

    def __init__(self, gstin: str, state: str = "none", message: str = ""):
        super().__init__(message or f"No active GST portal session for {gstin}")
        self.gstin, self.state, self.message = gstin, state, message


class LoginStateError(Exception):
    """A CAPTCHA or OTP was sent when the session was not waiting for one."""


@dataclass
class GstnSession:
    gstin: str
    username: str
    state: str = "signed_out"
    message: str = ""
    captcha_png: bytes | None = None
    started_at: float = field(default_factory=time.time)
    last_used: float = field(default_factory=time.time)
    context: Any = None
    page: Any = None
    lock: asyncio.Lock | None = None
    failure: dict | None = None
    # public Search Taxpayer only: "details" (Get details) or "filing" (Refresh returns filing status), the financial
    # years still to read, the rows read so far and the years done / not offered by the portal
    purpose: str = "details"
    fys: list = field(default_factory=list)
    filings: list = field(default_factory=list)
    fys_done: list = field(default_factory=list)
    fys_missing: list = field(default_factory=list)
    frequency: list = field(default_factory=list)  # Return filing frequency rows (this FY and the one before)
    frequency_message: str = ""
    frequency_read: bool = False

    def public(self) -> dict:
        idle = max(0, int(time.time() - self.last_used))
        return {"gstin": self.gstin, "username": self.username, "state": self.state, "message": self.message,
                "active": self.state == "active", "started_at": _iso(self.started_at), "last_used": _iso(self.last_used),
                "idle_seconds": idle, "idle_limit_minutes": M.IDLE_MINUTES}


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


class _Loop:
    """A private asyncio loop in a daemon thread. Playwright objects live on it and are only touched from it."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, name="gstn-portal", daemon=True)
        self.thread.start()

    def run(self, coro: Coroutine, timeout: float) -> Any:
        fut: Future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        return fut.result(timeout)


class SessionManager:
    def __init__(self) -> None:
        self._loop: _Loop | None = None
        self._pw = None
        self._browser = None
        self._sessions: dict[str, GstnSession] = {}
        self._searches: dict[str, GstnSession] = {}  # public Search Taxpayer pages waiting for their CAPTCHA, by GSTIN
        self._guard = threading.Lock()

    # ---- infrastructure ----
    def _call(self, coro: Coroutine, timeout: float = 180) -> Any:
        with self._guard:
            if self._loop is None:
                self._loop = _Loop()
        return self._loop.run(coro, timeout)

    async def _browser_ready(self):
        if self._browser is None or not self._browser.is_connected():
            from playwright.async_api import async_playwright  # imported lazily: the API runs without it until used

            if self._pw is None:
                self._pw = await async_playwright().start()
            opts: dict[str, Any] = {"headless": os.getenv("GSTN_HEADLESS", "1") not in ("0", "false", "no"),
                                    # Docker gives /dev/shm only 64 MB; Chromium crashes there without this flag
                                    "args": ["--disable-dev-shm-usage"]}
            if os.getenv("GSTN_BROWSER_PATH"):
                opts["executable_path"] = os.getenv("GSTN_BROWSER_PATH")
            elif os.getenv("GSTN_BROWSER_CHANNEL"):
                opts["channel"] = os.getenv("GSTN_BROWSER_CHANNEL")
            self._browser = await self._pw.chromium.launch(**opts)
        return self._browser

    async def _close(self, s: GstnSession | None) -> None:
        if s and s.context is not None:
            try:
                await s.context.close()
            except Exception:  # noqa: BLE001
                pass
            s.context = s.page = None

    def shutdown(self) -> None:
        if self._loop is None:
            return

        async def stop():
            for s in list(self._sessions.values()) + list(self._searches.values()):
                await self._close(s)
            if self._browser is not None:
                await self._browser.close()
            if self._pw is not None:
                await self._pw.stop()
        try:
            self._call(stop(), timeout=30)
        finally:
            self._browser = self._pw = None
            self._sessions.clear()
            self._searches.clear()

    # ---- status ----
    def status(self, gstin: str) -> dict:
        s = self._sessions.get(gstin)
        if s is None:
            return {"gstin": gstin, "state": "none", "active": False, "message": "", "username": None,
                    "idle_limit_minutes": M.IDLE_MINUTES}
        if s.state == "active" and time.time() - s.last_used > M.IDLE_MINUTES * 60:
            s.state, s.message = "expired", "Portal session timed out; sign in again."
        out = s.public()
        if s.state == "captcha" and s.captcha_png:
            import base64
            out["captcha_png"] = base64.b64encode(s.captcha_png).decode()
        return out

    # ---- sign-in, step by step ----
    def begin_login(self, gstin: str, username: str, password: str) -> dict:
        return self._call(self._begin(gstin, username, password))

    async def _begin(self, gstin: str, username: str, password: str) -> dict:
        await self._close(self._sessions.get(gstin))
        browser = await self._browser_ready()
        ctx = await browser.new_context(accept_downloads=True, locale="en-IN", viewport={"width": 1366, "height": 900})
        page = await ctx.new_page()
        s = GstnSession(gstin=gstin, username=username, context=ctx, page=page, lock=asyncio.Lock())
        self._sessions[gstin] = s
        d = PortalDriver(page, signing_in=True)
        try:
            await d.open_home()
            await d.open_login()

            async def fill():
                await page.locator(M.LOGIN_USERNAME).fill(username)
                await page.locator(M.LOGIN_PASSWORD).fill(password)
            await d.step("type username and password", fill)
            if await self._captcha_shown(page):
                return await self._wait_for_captcha(s, "Type the characters shown in the picture.")
            await d.click(M.LOGIN_SUBMIT, "click LOGIN")
            return await self._after_submit(s, d)
        except StepFailed as ex:
            return self._fail(s, ex)

    async def _captcha_shown(self, page) -> bool:
        try:
            await page.locator(M.CAPTCHA_IMAGE).locator("visible=true").first.wait_for(state="visible", timeout=2500)
            return True
        except Exception:  # noqa: BLE001
            return False

    async def _wait_for_captcha(self, s: GstnSession, message: str) -> dict:
        img = s.page.locator(M.CAPTCHA_IMAGE).locator("visible=true").first
        await s.page.wait_for_timeout(300)  # the picture is drawn after the element appears
        s.captcha_png = await img.screenshot()
        s.state, s.message = "captcha", message
        return self.status(s.gstin)

    async def _after_submit(self, s: GstnSession, d: PortalDriver) -> dict:
        """After LOGIN (or a CAPTCHA/OTP) the portal answers with the dashboard, an OTP box, a CAPTCHA, or an error."""
        page = s.page
        deadline = time.time() + M.STEP_TIMEOUT_MS / 1000
        while time.time() < deadline:
            try:
                answer = await self._read_answer(s)
            except Exception:  # noqa: BLE001 - the page is navigating between checks; look again
                answer = None
            if answer is not None:
                return answer
            await page.wait_for_timeout(300)
        # Keep what the portal was showing, so a screen this file does not recognise can be added to portal_map.py.
        shot, html, where = None, None, ""
        try:
            where = page.url.split("?")[0]
            shot = await page.screenshot(full_page=True)
            html = await page.content()
        except Exception:  # noqa: BLE001
            pass
        ex = StepFailed("wait for the portal's answer", f"no known screen within {M.STEP_TIMEOUT_MS // 1000} s"
                        + (f" (portal page: {where})" if where else ""), shot, html, list(d.trail))
        s.state, s.message, s.failure = "error", "The portal did not answer the sign-in in time. Try again.", ex.diagnostics()
        out = self.status(s.gstin)
        out["failure"] = {k: v for k, v in s.failure.items() if k != "html"}
        return out

    async def _read_answer(self, s: GstnSession) -> dict | None:
        page = s.page
        if await page.locator(M.SIGNED_IN_MARK).locator("visible=true").count():
            s.state, s.message, s.captcha_png = "active", "Signed in to the GST portal.", None
            s.started_at = s.last_used = time.time()
            return self.status(s.gstin)
        if await page.locator(M.OTP_INPUT).locator("visible=true").count():
            err = await _visible_text(page, M.LOGIN_ERROR)
            s.state, s.captcha_png = "otp", None
            s.message = err or "Enter the OTP the portal sent to the registered mobile / e-mail."
            return self.status(s.gstin)
        err = await _visible_text(page, M.LOGIN_ERROR)
        if await page.locator(M.CAPTCHA_IMAGE).locator("visible=true").count() and (err or s.state == "signed_out"):
            return await self._wait_for_captcha(s, err or "Type the characters shown in the picture.")
        if err:
            s.state, s.message = "error", err
            return self.status(s.gstin)
        return None

    def submit_captcha(self, gstin: str, text: str) -> dict:
        return self._call(self._captcha(gstin, text))

    async def _captcha(self, gstin: str, text: str) -> dict:
        s = self._need(gstin, "captcha")
        d = PortalDriver(s.page, signing_in=True)
        try:
            await d.step("type CAPTCHA", lambda: s.page.locator(M.CAPTCHA_INPUT).locator("visible=true").first.fill(text.strip()))
            await d.click(M.LOGIN_SUBMIT, "click LOGIN")
            s.state = "submitted"
            return await self._after_submit(s, d)
        except StepFailed as ex:
            return self._fail(s, ex)

    def refresh_captcha(self, gstin: str) -> dict:
        return self._call(self._refresh(gstin))

    async def _refresh(self, gstin: str) -> dict:
        s = self._need(gstin, "captcha")
        btn = s.page.locator(M.CAPTCHA_REFRESH).locator("visible=true")
        if await btn.count():
            await btn.first.click()
            await s.page.wait_for_timeout(600)
        return await self._wait_for_captcha(s, "New picture loaded.")

    def submit_otp(self, gstin: str, otp: str) -> dict:
        return self._call(self._otp(gstin, otp))

    async def _otp(self, gstin: str, otp: str) -> dict:
        s = self._need(gstin, "otp")
        d = PortalDriver(s.page, signing_in=True)
        try:
            await d.step("type OTP", lambda: s.page.locator(M.OTP_INPUT).locator("visible=true").first.fill(otp.strip()))
            await d.click(M.OTP_SUBMIT, "submit OTP")
            s.state = "submitted"
            return await self._after_submit(s, d)
        except StepFailed as ex:
            return self._fail(s, ex)

    def logout(self, gstin: str) -> dict:
        async def out():
            s = self._sessions.pop(gstin, None)
            await self._close(s)
        self._call(out(), timeout=30)
        return {"gstin": gstin, "state": "none", "active": False, "message": "Signed out of the GST portal."}

    def rekey(self, old: str, new: str) -> None:
        """Move a session to another key: a sign-in started by user name alone (Add client > Get details) belongs to the
        GSTIN the portal profile shows. A session already kept under `new` is closed and replaced."""
        if old == new:
            return

        async def move():
            s = self._sessions.pop(old, None)
            if s is None:
                return
            prev = self._sessions.pop(new, None)
            if prev is not None and prev is not s:
                await self._close(prev)
            s.gstin = new
            self._sessions[new] = s
        self._call(move(), timeout=30)

    def _need(self, gstin: str, state: str) -> GstnSession:
        s = self._sessions.get(gstin)
        if s is None or s.state != state:
            raise LoginStateError(f"The portal is not waiting for a {state.upper()} for {gstin}; start the sign-in again.")
        return s

    def _fail(self, s: GstnSession, ex: StepFailed) -> dict:
        s.state, s.message, s.failure = "error", f"Sign-in step failed - {ex.step}: {ex.message}", ex.diagnostics()
        out = self.status(s.gstin)
        out["failure"] = {k: v for k, v in s.failure.items() if k != "html"}
        return out

    # ---- public Search Taxpayer (no sign-in): GSTIN -> the portal's CAPTCHA -> the registration details ----
    def begin_search(self, gstin: str, purpose: str = "details", fys: list[str] | None = None) -> dict:
        """purpose "details": the registration details (Get details). "filing": after the search, also the filing table
        for each financial year in `fys` ('2026-27'), through the page's Show Filing Table (Refresh returns filing status)."""
        return self._call(self._search_begin(gstin, purpose, list(fys or [])), timeout=240)

    def submit_search(self, gstin: str, text: str) -> dict:
        return self._call(self._search_submit(gstin, text), timeout=240)

    def refresh_search(self, gstin: str) -> dict:
        return self._call(self._search_refresh(gstin))

    def cancel_search(self, gstin: str) -> None:
        async def out():
            await self._close(self._searches.pop(gstin, None))
        self._call(out(), timeout=30)

    def _search_out(self, s: GstnSession, result: dict | None = None) -> dict:
        import base64
        out: dict[str, Any] = {"gstin": s.gstin, "state": s.state, "message": s.message, "purpose": s.purpose}
        if s.purpose == "filing":
            out.update({"fys": list(s.fys), "fys_done": list(s.fys_done), "fys_missing": list(s.fys_missing)})
            if s.state == "done":
                out["filings"] = list(s.filings)
                out["frequency"] = list(s.frequency)
                out["frequency_message"] = s.frequency_message
        if s.state == "captcha" and s.captcha_png:
            out["captcha_png"] = base64.b64encode(s.captcha_png).decode()
        if result is not None:
            out["result"] = result
        if s.failure:
            out["failure"] = {k: v for k, v in s.failure.items() if k != "html"}
        return out

    async def _search_end(self, s: GstnSession) -> None:
        self._searches.pop(s.gstin, None)
        await self._close(s)

    async def _search_begin(self, gstin: str, purpose: str = "details", fys: list[str] | None = None) -> dict:
        await self._close(self._searches.pop(gstin, None))
        for old in [x for x in self._searches.values() if time.time() - x.started_at > M.IDLE_MINUTES * 60]:
            await self._search_end(old)  # searches opened and never finished
        browser = await self._browser_ready()
        ctx = await browser.new_context(locale="en-IN", viewport={"width": 1366, "height": 900})
        page = await ctx.new_page()
        s = GstnSession(gstin=gstin, username="", context=ctx, page=page, lock=asyncio.Lock(), purpose=purpose, fys=list(fys or []))
        self._searches[gstin] = s
        d = PortalDriver(page, signing_in=True)  # a public page: there is no session to expire
        try:
            await d.open_home()
            await d.open_search_taxpayer()

            async def fill():
                box = page.locator(M.SEARCH_TP_GSTIN)
                await box.click()
                await box.press_sequentially(gstin, delay=20)  # the CAPTCHA is drawn as the 15th character is typed
            await d.step("type GSTIN", fill)

            async def captcha():
                await page.locator(M.CAPTCHA_IMAGE).locator("visible=true").first.wait_for(state="visible", timeout=d.timeout)
            await d.step("wait for the CAPTCHA picture", captcha)
            await self._search_captcha(s, "Type the characters shown in the picture.")
            return self._search_out(s)
        except StepFailed as ex:
            s.state, s.message, s.failure = "error", f"Search step failed - {ex.step}: {ex.message}", ex.diagnostics()
            out = self._search_out(s)
            await self._search_end(s)
            return out

    async def _search_captcha(self, s: GstnSession, message: str) -> None:
        img = s.page.locator(M.CAPTCHA_IMAGE).locator("visible=true").first
        await s.page.wait_for_timeout(500)  # the picture is drawn after the element appears
        s.captcha_png = await img.screenshot()
        s.state, s.message = "captcha", message

    def _need_search(self, gstin: str) -> GstnSession:
        s = self._searches.get(gstin)
        if s is None or s.state != "captcha":
            raise LoginStateError(f"The portal is not waiting for a CAPTCHA for {gstin}; start the search again.")
        return s

    async def _search_refresh(self, gstin: str) -> dict:
        s = self._need_search(gstin)
        btn = s.page.locator(M.CAPTCHA_REFRESH).locator("visible=true")
        if await btn.count():
            await btn.first.click()
            await s.page.wait_for_timeout(600)
        await self._search_captcha(s, "New picture loaded.")
        return self._search_out(s)

    async def _search_submit(self, gstin: str, text: str) -> dict:
        s = self._need_search(gstin)
        page = s.page
        d = PortalDriver(page, signing_in=True)
        try:
            await d.step("type CAPTCHA", lambda: page.locator(M.CAPTCHA_INPUT).locator("visible=true").first.fill(text.strip()))
            # a retry after the portal asked for its CAPTCHA again: the earlier result is still on the page, so only the
            # portal's fresh reply counts (else the old year list is read while the page redraws it)
            stale = bool(await page.locator(M.SEARCH_TP_RESULT).locator("visible=true").count())
            async with d.listen(M.XHR_SEARCH_TP) as got:
                await d.click(M.SEARCH_TP_SUBMIT, "click SEARCH")
                found, err = await self._search_answer(page, got, need_reply=stale)
            if found:
                result = parse.parse_search([j for _, j in got], await d.page_text(), await d.tables())
                if not result.get("legal_name"):
                    raise StepFailed("read the search result", "The portal showed a result PracGST could not read.",
                                     await page.screenshot(full_page=True), await page.content(), list(d.trail))
                if s.purpose == "filing" and s.fys:
                    if not await self._search_filings(s, d):
                        await self._search_captcha(s, "The portal asked for its CAPTCHA again to show the next year. "
                                                      "Type the new picture to carry on.")
                        return self._search_out(s)
                    await self._search_frequency(s, d)
                    s.message = "Returns filing status read from the GST portal."
                else:
                    s.message = "Details read from the GST portal."
                s.state = "done"
                out = self._search_out(s, result)
                await self._search_end(s)
                return out
            if await page.locator(M.CAPTCHA_IMAGE).locator("visible=true").count() and (
                    not err or any(w in err.lower() for w in ("letter", "captcha", "character"))):
                await self._search_captcha(s, err or "The portal did not accept those characters. Try the new picture.")
                return self._search_out(s)
            s.state, s.message = "error", err or "The portal did not answer the search in time. Try again."
            out = self._search_out(s)
            await self._search_end(s)
            return out
        except StepFailed as ex:
            s.state, s.message, s.failure = "error", f"Search step failed - {ex.step}: {ex.message}", ex.diagnostics()
            out = self._search_out(s)
            await self._search_end(s)
            return out

    async def _search_filings(self, s: GstnSession, d: PortalDriver) -> bool:
        """Show Filing Table, then for each year left in s.fys: choose it, SEARCH, read the rows. Returns False when the
        portal wants its CAPTCHA again (the years read so far are kept; the next submit carries on)."""
        page = s.page
        sel = page.locator(M.SEARCH_TP_FY_SELECT).locator("visible=true").first
        if not await sel.count():  # after a CAPTCHA retry the list may still be open (its button is then disabled)
            await d.click(M.SEARCH_TP_FILING_BUTTON, "click Show Filing Table")
        await d.step("wait for the Financial Year list", lambda: sel.wait_for(state="visible", timeout=d.timeout))
        while s.fys:
            fy = s.fys[0]
            label = f"{fy[:4]}-{int(fy[:4]) + 1}"  # the portal lists years as 2026-2027
            options = [o.strip() for o in await sel.locator("option").all_inner_texts()]
            if label not in options:
                s.fys.pop(0)
                s.fys_missing.append(fy)  # not offered: before registration, or too old for the public page
                continue
            await d.step(f"choose financial year {label}", lambda label=label: sel.select_option(label=label))
            for attempt in range(1, M.RETRY_TRIES + 1):
                async with d.listen(M.XHR_FILING) as got:
                    await d.click(M.SEARCH_TP_FY_SEARCH, f"click SEARCH for {label}" + (f" (try {attempt})" if attempt > 1 else ""))
                    await self._filing_answer(page, got)
                replies = [j for _, j in got if isinstance(j, dict)]
                codes = [str(j.get("errorCode") or "") for j in replies]
                if not any(c in M.RETRY_CODES for c in codes) or attempt == M.RETRY_TRIES:
                    break
                await page.wait_for_timeout(M.RETRY_WAIT_MS)  # the portal's own fault: wait, then press SEARCH again
            if any(c in M.CAPTCHA_AGAIN_CODES for c in codes):
                return False
            for j in replies:
                if j.get("errorCode"):
                    code = str(j["errorCode"])
                    text = M.PORTAL_ERROR_TEXT.get(code) or j.get("message") or ""
                    e = f"{text} ({code})" if text else code
                    if code in M.RETRY_CODES:
                        e += f". Asked {M.RETRY_TRIES} times; this is on the GST portal's side, so try this client again later"
                    raise StepFailed(f"read the filing table for {label}", f"The portal answered: {e}",
                                     await page.screenshot(full_page=True), await page.content(), list(d.trail))
            rows = parse.parse_filings(replies, await page.evaluate(_FILING_TABLES_JS))
            for r in rows:
                r["fy_asked"] = fy
            s.filings.extend(rows)
            s.fys.pop(0)
            s.fys_done.append(fy)
        return True

    async def _search_frequency(self, s: GstnSession, d: PortalDriver) -> None:
        """Return filing frequency for this FY and the one before (the page shows the current year, then a button switches
        to the previous one). Never fails the refresh: a problem is kept as frequency_message."""
        if s.frequency_read:
            return
        from datetime import date as _date

        from ..gst.periods import fy_of_period, period_of
        cur = fy_of_period(period_of(_date.today()))
        prev = f"{int(cur[:4]) - 1}-{cur[2:4]}"
        page = s.page
        rows: list[dict] = []
        msgs: list[str] = []
        try:
            for fy, sel, what in ((cur, M.SEARCH_TP_FREQ_BUTTON, "click Return filing frequency"),
                                  (prev, M.SEARCH_TP_FREQ_TOGGLE, "switch Return filing frequency to the previous year")):
                async with d.listen(M.XHR_FREQUENCY) as got:
                    await d.click(sel, what)
                    await self._reply(page, got)
                got_rows, msg = parse.parse_frequency([j for _, j in got], await page.evaluate(_FILING_TABLES_JS), fy)
                rows += got_rows
                if msg:
                    msgs.append(f"{fy}: {msg}")
        except StepFailed as ex:
            msgs.append(f"Return filing frequency could not be read ({ex.step}: {ex.message})")
        s.frequency, s.frequency_message, s.frequency_read = rows, "; ".join(msgs), True

    async def _reply(self, page, got: list, seconds: float = 6) -> None:
        deadline = time.time() + seconds
        while time.time() < deadline and not any(isinstance(j, dict) for _, j in got):
            await page.wait_for_timeout(250)
        await page.wait_for_timeout(500)  # let the page draw it

    async def _filing_answer(self, page, got: list) -> None:
        """Wait for the portal's reply to a filing-table SEARCH (its JSON, or a drawn table / "no record" line)."""
        deadline = time.time() + M.STEP_TIMEOUT_MS / 1000
        while time.time() < deadline:
            if any(isinstance(j, dict) for _, j in got):
                await page.wait_for_timeout(500)  # let the page draw the tables
                return
            try:
                if await page.locator(M.SEARCH_TP_NO_RECORD).locator("visible=true").count():
                    return
                if not got and await page.locator(M.SEARCH_TP_FILING_TABLE).locator("visible=true").count():
                    await page.wait_for_timeout(1500)  # drawn without a reply PracGST could read: give the JSON a moment
                    return
            except Exception:  # noqa: BLE001 - redrawing
                pass
            await page.wait_for_timeout(300)

    async def _search_answer(self, page, got: list, need_reply: bool = False) -> tuple[bool, str]:
        """After SEARCH the page shows the result, or a message (wrong CAPTCHA, no such GSTIN). Returns (found, message).
        A message left on the page by an earlier try is not an answer: the portal's reply to this click (its JSON) is
        waited for first, and the page's text is trusted alone only when no reply could be read."""
        start = time.time()
        deadline = start + M.STEP_TIMEOUT_MS / 1000
        if need_reply:  # wait for the reply, then for the page's follow-up calls to finish (1 s with nothing new)
            seen, quiet = -1, time.time()
            while time.time() < deadline:
                n = len(got)
                if n != seen:
                    seen, quiet = n, time.time()
                elif n and time.time() - quiet > 1.0:
                    break
                await page.wait_for_timeout(200)
        while time.time() < deadline:
            try:
                if await page.locator(M.SEARCH_TP_RESULT).locator("visible=true").count():
                    return True, ""
                replied = [j for _, j in got if isinstance(j, dict)]
                if replied or time.time() - start > 5:
                    await page.wait_for_timeout(700)  # let the page draw the reply (result, or message and new CAPTCHA)
                    if await page.locator(M.SEARCH_TP_RESULT).locator("visible=true").count():
                        return True, ""
                    err = ""
                    for j in replied:
                        if j.get("errorCode") or j.get("error"):
                            e = j.get("message") or j.get("error") or j.get("errorCode")
                            err = (e.get("message") if isinstance(e, dict) else str(e)) or ""
                            break
                    err = err or await _visible_text(page, M.SEARCH_TP_ERROR)
                    if err:
                        return False, err
            except Exception:  # noqa: BLE001 - the page is redrawing between checks; look again
                pass
            await page.wait_for_timeout(300)
        return False, ""

    # ---- running work in a live session ----
    def run(self, gstin: str, job: Callable[[PortalDriver], Awaitable[Any]], timeout: float = 240) -> tuple[Any, list[str]]:
        """Run `job(driver)` inside the GSTIN's live session. Returns (result, step trail).
        Raises SessionRequired when there is no live session, StepFailed when a portal step fails."""
        return self._call(self._run(gstin, job), timeout=timeout)

    async def _run(self, gstin: str, job):
        s = self._sessions.get(gstin)
        st = self.status(gstin)["state"]
        if s is None or st != "active":
            raise SessionRequired(gstin, st, s.message if s else "")
        async with s.lock:
            d = PortalDriver(s.page)
            try:
                result = await job(d)
            except SessionExpired:
                s.state, s.message = "expired", "The portal ended the session; sign in again."
                raise SessionRequired(gstin, "expired", s.message)
            s.last_used = time.time()
            return result, d.trail


async def _visible_text(page, selector: str) -> str:
    loc = page.locator(selector).locator("visible=true")
    if await loc.count() == 0:
        return ""
    txt = " ".join((await loc.all_inner_texts()))
    return " ".join(txt.split())[:300]


manager = SessionManager()


# Each visible table with the heading drawn above it ("Filing details for GSTR3B"), for the filing-table fallback.
_FILING_TABLES_JS = """() => [...document.querySelectorAll('table')].filter(t => t.offsetParent !== null).map(t => {
  let el = t, h = '';
  while (el && !h) { const p = el.previousElementSibling; if (p) { el = p; if (/^H[1-6]$/.test(p.tagName)) h = p.innerText; else {
    const q = p.querySelector && p.querySelector('h1,h2,h3,h4,h5,h6'); if (q) h = q.innerText; } } else { el = el.parentElement; } }
  return {heading: h || '', rows: [...t.querySelectorAll('tr')].map(r => [...r.cells].map(c => c.innerText.trim()))};
})"""
