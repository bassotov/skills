"""Shared plumbing: open a browser, get a page into a state worth measuring."""
from __future__ import annotations

import ipaddress
import re
import sys
import urllib.parse
from contextlib import contextmanager
from pathlib import Path

JS = Path(__file__).parent / "js"
WIDTH, HEIGHT = 1440, 900


def die(msg: str) -> None:
    sys.exit(f"✗ {msg}")


def norm_url(url: str) -> str:
    if url.startswith("file://") or re.match(r"^https?://", url):
        return url
    if Path(url).exists():
        return Path(url).resolve().as_uri()
    return "https://" + url


def slug_for(url: str) -> str:
    s = re.sub(r"^\w+://(www\.)?", "", url).split("?")[0].split("#")[0].rstrip("/").lower()
    if url.startswith("file://"):
        s = "/".join(s.split("/")[-2:])
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "page"


def keep_local(folder: Path) -> None:
    """Other people's pictures and pages should not end up in a public repo by accident.
    One .gitignore per captured site, never in a folder the user owns."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".gitignore").write_text("# Captured from somebody's site, so it stays local. Notes (*.md) can be committed.\n*\n!*/\n!*.md\n")


def is_private(url: str) -> bool:
    """An address on this computer or network. A public page has no business naming one."""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")) or "." not in host and ":" not in host:
        return True
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False


@contextmanager
def browser():
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as p:
        b = None
        # An installed Chrome or Edge saves a 150MB download. Fall back to Playwright's own.
        for channel in ("chrome", "msedge", None):
            try:
                b = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except Error:
                continue
        if b is None:
            die("no browser found. Install Chrome, or run:  uv run --with playwright playwright install chromium")
        try:
            yield p, b
        finally:
            b.close()


def open_page(ctx, url: str):
    from playwright.sync_api import Error

    page = ctx.new_page()
    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
    except Error as e:
        die(f"could not open {url}: {str(e).splitlines()[0]}")
    if resp and resp.status >= 400:
        die(f"{url} answered {resp.status}. The site may block automated browsers. "
            "Ask the user for screenshots instead of trying to get around it.")
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Error:
        pass  # sites with analytics or live data never go idle
    page.wait_for_timeout(1500)
    return page


def run_js(page, *files: str, tail: str = "return report;", keep_fixed: bool = False):
    body = "\n".join((JS / f).read_text() for f in files)
    if keep_fixed:  # leave pinned layers pinned, for looking at a scrolled page
        body = body.replace("if (cs.position !== 'fixed') continue;", "continue;")
    return page.evaluate("async () => {\n" + body + ("\n" + tail if tail else "") + "\n}")


def desktop(b, width=WIDTH, height=HEIGHT, scale=2, still=True):
    return b.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale,
                         bypass_csp=True, reduced_motion="reduce" if still else "no-preference")


def phone(p, b, still=True):
    d = dict(p.devices["iPhone 15"])
    d.pop("default_browser_type", None)
    return b.new_context(**d, bypass_csp=True, reduced_motion="reduce" if still else "no-preference")


def full_shot(page, path: Path) -> bool:
    """The whole page. Chrome silently repeats the picture from the top past 16,384
    pixels, so tall pages are taken in pieces and put together."""
    import io

    from PIL import Image
    from playwright.sync_api import Error

    w = page.viewport_size["width"]
    h = page.evaluate("Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)")
    dpr = page.evaluate("devicePixelRatio")
    try:
        if h * dpr < 16000:
            page.screenshot(path=str(path), full_page=True, timeout=60000)
            return True
        whole = Image.new("RGB", (w, h))
        for y in range(0, h, 4000):
            part = page.screenshot(full_page=True, scale="css", timeout=60000,
                                   clip={"x": 0, "y": y, "width": w, "height": min(4000, h - y)})
            whole.paste(Image.open(io.BytesIO(part)).convert("RGB"), (0, y))
        whole.save(path)
        return True
    except Error as e:
        print(f"  ! full-page screenshot failed: {str(e).splitlines()[0]}", file=sys.stderr)
        return False
