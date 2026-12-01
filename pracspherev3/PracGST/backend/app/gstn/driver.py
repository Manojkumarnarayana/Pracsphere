"""Step-by-step browser driver for the GST portal (Playwright, async).

Every action is a named step. The trail of step names is kept on the fetch record, and a step that fails raises
`StepFailed` carrying a screenshot and the page HTML, so a changed portal screen can be fixed in `portal_map.py`
without guessing.
"""
from __future__ import annotations

import asyncio
import base64
import json
import re
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Awaitable, Callable

from . import portal_map as M


class StepFailed(Exception):
    def __init__(self, step: str, message: str, screenshot_png: bytes | None = None, html: str | None = None,
                 trail: list[str] | None = None):
        super().__init__(f"{step}: {message}")
        self.step = step
        self.message = message
        self.screenshot_png = screenshot_png
        self.html = html
        self.trail = trail or []

    def diagnostics(self) -> dict:
        return {"step": self.step, "message": self.message, "trail": self.trail,
                "screenshot_png": base64.b64encode(self.screenshot_png).decode() if self.screenshot_png else None,
                "html": (self.html or "")[:200_000]}


class SessionExpired(Exception):
    """The portal sent the browser back to its login page: the session is over and the user must sign in again."""


class PortalDriver:
    def __init__(self, page: Any, timeout_ms: int | None = None, signing_in: bool = False):
        self.page = page
        self.signing_in = signing_in  # on the login page a failed step is a failed step, not an expired session
        self.timeout = timeout_ms or M.STEP_TIMEOUT_MS
        self.trail: list[str] = []

    # ---- framework ----
    async def step(self, name: str, fn: Callable[[], Awaitable[Any]]) -> Any:
        self.trail.append(name)
        try:
            return await fn()
        except (StepFailed, SessionExpired):
            raise
        except Exception as ex:  # noqa: BLE001 - every failure becomes a StepFailed with evidence
            if not self.signing_in and await self.on_login_page():
                raise SessionExpired() from ex
            shot, html = None, None
            try:
                shot = await self.page.screenshot(full_page=True)
                html = await self.page.content()
            except Exception:  # noqa: BLE001
                pass
            raise StepFailed(name, _short(ex), shot, html, list(self.trail)) from ex

    async def on_login_page(self) -> bool:
        try:
            return "/services/login" in (self.page.url or "") or await self.page.locator(M.LOGIN_USERNAME).count() > 0
        except Exception:  # noqa: BLE001
            return False

    # ---- navigation ----
    async def open_home(self) -> None:
        async def go():
            await self.page.goto(M.home_url(), wait_until="domcontentloaded", timeout=self.timeout)
        await self.step("open GST portal home page", go)
        await self.close_popups()
        if not self.signing_in:
            try:  # signed-in pages carry Logout; the public home page means the portal ended the session
                await self.page.locator(M.SIGNED_IN_MARK).locator("visible=true").first.wait_for(state="visible", timeout=5000)
            except Exception as ex:  # noqa: BLE001
                raise SessionExpired() from ex

    async def close_popups(self) -> None:
        """Close the announcement banner the portal lays over a page (it covers the Login button and the menus).
        The banner comes and goes with the portal's notices, so its absence or a failed close is not an error."""
        try:
            popup = self.page.locator(M.HOME_POPUP).locator("visible=true")
            try:  # the banner is drawn by script shortly after the page loads
                await popup.first.wait_for(state="visible", timeout=2500)
            except Exception:  # noqa: BLE001 - no banner today
                return
            for _ in range(3):  # a banner can be followed by another
                close = self.page.locator(M.HOME_POPUP_CLOSE).locator("visible=true")
                if await close.count():
                    await close.first.click(timeout=3000)
                else:
                    await self.page.keyboard.press("Escape")
                await self.page.wait_for_timeout(400)
                if await popup.count() == 0:
                    self.trail.append("close announcement banner")
                    return
        except Exception:  # noqa: BLE001
            return

    async def click_menu(self, path: tuple[str, ...]) -> None:
        """Click through a menu path the way a person does: hover/click each level, then click the last item."""
        for i, label in enumerate(path):
            last = i == len(path) - 1

            async def one(label=label, last=last):
                link = self.page.locator(f"a:text-is('{label}')").locator("visible=true")
                if await link.count() == 0:  # menu items appear on hover of their parent: hover the parent once more
                    await self.page.wait_for_timeout(250)
                    link = self.page.locator(f"a:text-is('{label}')").locator("visible=true")
                first = link.first
                await first.wait_for(state="visible", timeout=self.timeout)
                await first.hover()
                if last:
                    async with self.page.expect_navigation(wait_until="domcontentloaded", timeout=self.timeout):
                        await first.click()
                else:
                    nxt = path[i + 1]
                    if await self.page.locator(f"a:text-is('{nxt}')").locator("visible=true").count() == 0:
                        await first.click()
            await self.step(f"menu: {label}", one)
        if not self.signing_in and await self.on_login_page():
            raise SessionExpired()

    async def open_login(self) -> None:
        """Home page -> Login. If the Login button cannot be clicked (something still covers it), open the portal's
        public login page, the second public entry point."""
        try:
            await self.click(M.HOME_LOGIN_LINK, "click Login", navigate=True)
        except StepFailed:
            async def go():
                await self.page.goto(M.login_url(), wait_until="domcontentloaded", timeout=self.timeout)
                await self.page.locator(M.LOGIN_USERNAME).wait_for(state="visible", timeout=self.timeout)
            await self.step("open GST portal login page", go)

    async def click(self, selector: str, name: str, navigate: bool = False) -> None:
        async def go():
            loc = self.page.locator(selector).locator("visible=true").first
            await loc.wait_for(state="visible", timeout=self.timeout)
            if navigate:
                async with self.page.expect_navigation(wait_until="domcontentloaded", timeout=self.timeout):
                    await loc.click(timeout=self.timeout)
            else:
                await loc.click(timeout=self.timeout)
        await self.step(name, go)

    async def shown(self, selector: str, wait_ms: int = 0) -> bool:
        """Whether something matching `selector` is visible (optionally waiting a little for it to be drawn)."""
        loc = self.page.locator(selector).locator("visible=true")
        if wait_ms:
            try:
                await loc.first.wait_for(state="visible", timeout=wait_ms)
            except Exception:  # noqa: BLE001
                return False
        return await loc.count() > 0

    async def select_if_present(self, selector: str, label_or_value: str, name: str) -> bool:
        """Pick an option by its visible text or value. Forms differ between portal screens, so a missing select is
        not an error (returns False)."""
        loc = self.page.locator(selector).locator("visible=true")
        if await loc.count() == 0:
            return False

        async def go():
            el = loc.first
            values = await el.evaluate("s => [...s.options].map(o => [o.value, o.textContent.trim()])")
            for v, t in values:
                if label_or_value in (v, t) or t.replace(" ", "") == label_or_value.replace(" ", ""):
                    await el.select_option(value=v)
                    return
            raise ValueError(f"option {label_or_value!r} not offered (have {[t for _, t in values][:12]})")
        await self.step(name, go)
        return True

    # ---- reading ----
    @asynccontextmanager
    async def listen(self, fragments: tuple[str, ...]) -> AsyncIterator[list[tuple[str, Any]]]:
        """Collect JSON responses whose URL contains one of `fragments` while the body of the `async with` runs."""
        got: list[tuple[str, Any]] = []
        pending: list[asyncio.Task] = []

        async def read(resp):
            try:
                if "json" not in (resp.headers.get("content-type") or "") and not resp.url.lower().endswith(".json"):
                    return
                got.append((resp.url, await resp.json()))
            except Exception:  # noqa: BLE001 - unreadable bodies are skipped, the table fallback still runs
                return

        def on_response(resp):
            url = resp.url.lower()
            if any(f in url for f in fragments):
                pending.append(asyncio.ensure_future(read(resp)))

        self.page.on("response", on_response)
        try:
            yield got
            try:
                await self.page.wait_for_load_state("networkidle", timeout=min(self.timeout, 8000))
            except Exception:  # noqa: BLE001 - long-polling pages never go idle; what arrived is enough
                pass
            if pending:
                await asyncio.wait(pending, timeout=5)
        finally:
            self.page.remove_listener("response", on_response)

    async def tables(self) -> list[dict]:
        """Every visible table as {headers, rows:[{header: cell}]}."""
        return await self.page.evaluate(_TABLES_JS)

    async def label_values(self) -> dict[str, str]:
        """Label/value pairs shown on a details page (dt/dd, th/td, label + following text)."""
        return await self.page.evaluate(_LABELS_JS)

    async def page_text(self) -> str:
        """The visible text of the page, one line per block (what a person reads top to bottom)."""
        return await self.page.evaluate("() => document.body.innerText")

    async def open_search_taxpayer(self) -> None:
        """Home page -> Search Taxpayer -> Search by GSTIN/UIN. If the menu cannot be clicked, open the public
        search page itself (a public entry point, like the login page)."""
        top, item = M.PATH_SEARCH_TP
        quick = min(self.timeout, 6000)  # a renamed or covered menu should fall back quickly

        async def menu():
            head = self.page.locator(f":is(a, button):text-is('{top}')").locator("visible=true").first
            await head.wait_for(state="visible", timeout=quick)
            await head.hover()
            link = self.page.locator(f"a:text-is('{item}')").locator("visible=true")
            if await link.count() == 0:
                await head.click()
            await link.first.wait_for(state="visible", timeout=quick)
            async with self.page.expect_navigation(wait_until="domcontentloaded", timeout=self.timeout):
                await link.first.click()
            await self.page.locator(M.SEARCH_TP_GSTIN).wait_for(state="visible", timeout=self.timeout)
        try:
            await self.step(f"menu: {top} > {item}", menu)
        except StepFailed:
            async def go():
                await self.page.goto(M.search_tp_url(), wait_until="domcontentloaded", timeout=self.timeout)
                await self.page.locator(M.SEARCH_TP_GSTIN).wait_for(state="visible", timeout=self.timeout)
            await self.step("open Search Taxpayer page", go)

    async def download(self, target: Any, name: str) -> tuple[str, bytes]:
        """Click `target` (a selector, or a locator such as the download icon of one table row) and keep the file."""
        async def go():
            loc = self.page.locator(target).locator("visible=true").first if isinstance(target, str) else target
            await loc.wait_for(state="visible", timeout=self.timeout)
            async with self.page.expect_download(timeout=max(self.timeout, 60000)) as info:
                await loc.click()
            dl = await info.value
            path = await dl.path()
            with open(path, "rb") as fh:
                return dl.suggested_filename, fh.read()
        return await self.step(name, go)


def _short(ex: Exception) -> str:
    msg = str(ex).strip().splitlines()[0] if str(ex).strip() else type(ex).__name__
    return re.sub(r"\s+", " ", msg)[:300]


def first_json(captured: list[tuple[str, Any]]) -> Any:
    return captured[0][1] if captured else None


def dumps(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, default=str)


_TABLES_JS = r"""
() => [...document.querySelectorAll('table')].filter(t => t.offsetParent !== null).map(t => {
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  let headers = [...t.querySelectorAll('thead th')].map(th => clean(th.innerText));
  let bodyRows = [...t.querySelectorAll('tbody tr')];
  if (!headers.length) {
    const first = t.querySelector('tr');
    if (!first) return {headers: [], rows: []};
    headers = [...first.querySelectorAll('th,td')].map(c => clean(c.innerText));
    bodyRows = [...t.querySelectorAll('tr')].slice(1);
  }
  const rows = bodyRows.map(tr => {
    const cells = [...tr.querySelectorAll('td,th')].map(c => clean(c.innerText));
    const o = {}; headers.forEach((h, i) => { if (h) o[h] = cells[i] ?? ''; });
    o.__cells = cells; return o;
  }).filter(r => r.__cells.some(c => c));
  return {headers, rows};
})
"""

_LABELS_JS = r"""
() => {
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const out = {};
  document.querySelectorAll('dt').forEach(dt => { const dd = dt.nextElementSibling; if (dd) out[clean(dt.innerText)] = clean(dd.innerText); });
  document.querySelectorAll('tr').forEach(tr => { const c = tr.querySelectorAll('th,td'); if (c.length === 2) out[clean(c[0].innerText)] = clean(c[1].innerText); });
  document.querySelectorAll('label, strong, b').forEach(l => {
    const k = clean(l.innerText); if (!k || k.length > 60 || out[k]) return;
    const sib = l.nextElementSibling || (l.parentElement && l.parentElement.nextElementSibling);
    if (sib) { const v = clean(sib.innerText); if (v && v.length < 400) out[k] = v; }
  });
  return out;
}
"""
