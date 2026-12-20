"""Playwright-backed browser driver: observes the page as a compact Snapshot and performs
Actions. Refs (`eN`) are only valid until the next observe(); the runner always observes
before it acts.

Threading: Playwright sync objects belong to the thread that created them. A
BrowserSession and every driver it creates must be used from one thread.
"""
from __future__ import annotations

import os
from pathlib import Path
from types import TracebackType
from typing import Any
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import Browser, Locator, Page, Playwright, sync_playwright

from deopt.schema import LOCATOR_PATTERN, REF_PATTERN, Action, Snapshot

REF_ATTRIBUTE = "data-deopt-ref"

SNAPSHOT_JS = """
() => {
  const isVisible = (el) => { if (el.closest('[hidden]')) return false; const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden') return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const labelOf = (el) => { if (el.id) { const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) return l.textContent.trim(); }
    const al = el.getAttribute('aria-label'); if (al) return al.trim(); const wrap = el.closest('label'); if (wrap) return wrap.textContent.trim();
    return (el.getAttribute('placeholder') || el.name || '').trim(); };
  const roleOf = (el) => { const r = el.getAttribute('role'); if (r) return r; const t = el.tagName.toLowerCase();
    if (t === 'a') return 'link'; if (t === 'button') return 'button'; if (t === 'select') return 'combobox'; if (t === 'textarea') return 'textbox';
    if (t === 'input') { const ty = (el.type || 'text').toLowerCase(); if (ty === 'checkbox') return 'checkbox'; if (ty === 'submit' || ty === 'button') return 'button'; return 'textbox'; }
    if (/^h[1-6]$/.test(t)) return 'heading'; return null; };
  document.querySelectorAll('[data-deopt-ref]').forEach((e) => e.removeAttribute('data-deopt-ref'));
  const sel = 'a[href],button,input:not([type=hidden]),select,textarea,h1,h2,[role=tab],[role=status],[role=alert],[role=dialog]';
  let n = 0; const out = [];
  for (const el of document.querySelectorAll(sel)) {
    const role = roleOf(el); if (!role) continue; const vis = isVisible(el);
    const isField = role === 'textbox' || role === 'combobox' || role === 'checkbox';
    if (!vis && !isField) continue;
    let name; if (isField) name = labelOf(el); else if (role === 'dialog') name = el.getAttribute('aria-label') || '';
    else name = (el.getAttribute('aria-label') || el.textContent || '').replace(/\\s+/g, ' ').trim();
    let value = null; if (isField) value = role === 'checkbox' ? String(el.checked) : (el.tagName === 'SELECT' ? (el.selectedOptions[0] ? el.selectedOptions[0].textContent.trim() : '') : el.value);
    const options = el.tagName === 'SELECT' ? Array.from(el.options).map((o) => o.textContent.trim()) : null;
    const selected = role === 'tab' ? el.getAttribute('aria-selected') === 'true' : null;
    let ref = null; if (vis) { n += 1; ref = 'e' + n; el.setAttribute('data-deopt-ref', ref); }
    out.push({ ref, role, name, value, visible: vis, selected, options });
  }
  return { url: location.href, title: document.title, elements: out };
}
"""


class DriverError(RuntimeError):
    """An action could not be performed on the page."""


class PermissionDenied(DriverError):
    """An action tried to leave the allowed origins."""


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


class PlaywrightDriver:
    """Implements the Driver protocol over one Playwright page in its own context."""

    def __init__(
        self,
        page: Page,
        base_url: str,
        allowed_origins: list[str] | None = None,
        action_timeout_ms: int = 2500,
    ) -> None:
        self._page = page
        self.base_url = base_url.rstrip("/")
        self.allowed_origins = list(allowed_origins) if allowed_origins is not None else [_origin(self.base_url)]
        self.action_timeout_ms = action_timeout_ms

    def observe(self) -> Snapshot:
        raw: Any
        try:
            self._page.wait_for_load_state("domcontentloaded")
            raw = self._page.evaluate(SNAPSHOT_JS)
        except Exception:
            # A navigation can start between the wait and the evaluate; retry once on the settled page.
            self._page.wait_for_load_state("domcontentloaded")
            raw = self._page.evaluate(SNAPSHOT_JS)
        return Snapshot.model_validate(raw)

    def act(self, action: Action) -> None:
        try:
            self._perform(action)
        except DriverError:
            raise
        except Exception as exc:
            raise DriverError(f"{action.type} {action.target!r} failed: {exc}") from exc

    def _perform(self, action: Action) -> None:
        if action.type == "navigate":
            self._navigate(action.target)
            return
        if action.type == "scroll":
            self._page.mouse.wheel(0, int(action.value or 600))
            return
        if action.type == "back":
            self._page.go_back()
            return
        if action.type == "home":
            self._navigate(self.base_url)
            return
        locator = self._locate(action.target)
        if action.type == "click":
            locator.click(timeout=self.action_timeout_ms)
            self._page.wait_for_load_state("domcontentloaded")
        elif action.type == "type":
            locator.fill(action.value or "", timeout=self.action_timeout_ms)
        elif action.type == "select":
            locator.select_option(label=action.value or "", timeout=self.action_timeout_ms)
        else:
            raise DriverError(f"unsupported action type: {action.type}")

    def _navigate(self, target: str) -> None:
        url = urljoin(self.base_url + "/", target)
        origin = _origin(url)
        if origin not in self.allowed_origins:
            raise PermissionDenied(f"navigation to {origin} is not allowed")
        self._page.goto(url, timeout=self.action_timeout_ms * 4)
        self._page.wait_for_load_state("domcontentloaded")

    def _locate(self, target: str) -> Locator:
        if REF_PATTERN.match(target):
            return self._page.locator(f'[{REF_ATTRIBUTE}="{target}"]')
        match = LOCATOR_PATTERN.match(target)
        if match is not None:
            role = match.group("role")
            name = match.group("name")
            return self._page.get_by_role(role, name=name, exact=True).first  # type: ignore[arg-type]
        return self._page.locator(target)

    def close(self) -> None:
        self._page.context.close()


CHROMIUM_ENV = "DEOPT_CHROMIUM_PATH"


def _installed_headless_shell() -> str | None:
    """Newest headless shell in the Playwright browser cache. Used only when the revision pinned
    by the installed Playwright package is not present on this machine."""
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        base = Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"])
    elif os.name == "nt":
        base = Path.home() / "AppData" / "Local" / "ms-playwright"
    else:
        base = Path.home() / ".cache" / "ms-playwright"
    shell_name = "chrome-headless-shell.exe" if os.name == "nt" else "chrome-headless-shell"
    chrome_name = "chrome.exe" if os.name == "nt" else "chrome"
    shells = sorted(base.glob(f"chromium_headless_shell-*/*/{shell_name}"))
    if shells:
        return str(shells[-1])
    builds = sorted(base.glob(f"chromium-*/*/{chrome_name}"))
    return str(builds[-1]) if builds else None


class BrowserSession:
    """Owns one Chromium process. Use as a context manager or call start()/close().

    The browser is taken from `executable_path`, then `DEOPT_CHROMIUM_PATH`, then Playwright's
    pinned build, and finally the newest headless shell already in the Playwright cache.
    Create and use a BrowserSession in a single thread (Playwright sync API).
    """

    def __init__(self, *, headless: bool = True, executable_path: str | None = None) -> None:
        self.headless = headless
        self.executable_path = executable_path
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    def start(self) -> None:
        if self._browser is not None:
            return
        self._playwright = sync_playwright().start()
        explicit = self.executable_path or os.environ.get(CHROMIUM_ENV)
        if explicit:
            self._browser = self._playwright.chromium.launch(headless=self.headless, executable_path=explicit)
            return
        try:
            self._browser = self._playwright.chromium.launch(headless=self.headless)
        except Exception as exc:
            fallback = _installed_headless_shell()
            if fallback is None or "Executable doesn't exist" not in str(exc):
                self._playwright.stop()
                self._playwright = None
                raise
            self._browser = self._playwright.chromium.launch(headless=self.headless, executable_path=fallback)

    def new_driver(
        self,
        base_url: str,
        cookies: dict[str, str] | None = None,
        allowed_origins: list[str] | None = None,
        action_timeout_ms: int = 2500,
    ) -> PlaywrightDriver:
        self.start()
        assert self._browser is not None
        context = self._browser.new_context()
        if cookies:
            context.add_cookies([{"name": name, "value": value, "url": base_url} for name, value in cookies.items()])
        page = context.new_page()
        return PlaywrightDriver(page, base_url, allowed_origins=allowed_origins, action_timeout_ms=action_timeout_ms)

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None

    def __enter__(self) -> BrowserSession:
        self.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


__all__ = [
    "BrowserSession",
    "DriverError",
    "PermissionDenied",
    "PlaywrightDriver",
    "SNAPSHOT_JS",
]
