#!/usr/bin/env -S uv run --quiet
# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright>=1.49", "pillow>=10", "fonttools>=4.50", "brotli>=1.1"]
# ///
"""Open a page the way a visitor would and write down everything measurable about its design.

  capture.py URL [URL ...]      one or more pages
  capture.py URL --quick        skip images and the offline copy

Writes to design-refs/<site>/:
  report.md        read this first: type, colour, space, shape, texture, motion, stack
  walk.jpg         the scroll as one numbered sheet
  walk/NN.jpg      every screen as a visitor sees it, animations and pinned parts included
  phone.jpg        the whole page on a phone, cut into columns
  desktop.png      the whole page in one piece    mobile.png   the same on a phone
  assets/          images, icons and drawings, sorted by the job they do
  page.mhtml       offline copy, opens in Chrome
  design.json      all the raw numbers
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import math
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import HEIGHT, JS, WIDTH, browser, desktop, full_shot, is_private, keep_local, norm_url, open_page, phone, run_js, slug_for

MAX_STOPS = 24


# ------------------------------------------------------------------ the walk
def walk(b, url: str, out: Path) -> dict:
    """Scroll down with motion on. Every stop is a real screen, so pinned and
    scroll-driven pages come out right, which a full-page screenshot can't do."""
    ctx = desktop(b, scale=1, still=False)
    page = open_page(ctx, url)
    page.evaluate((JS / "motion.js").read_text())
    # Answer the cookie banner first, or it sits in every frame.
    consent = (JS / "reveal.js").read_text().split("// ------------------------------------------------------------ 3.")[0]
    page.evaluate("async () => {\n" + consent + "\n}")
    height = page.evaluate("Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)")
    stops = max(1, min(MAX_STOPS, math.ceil((height - HEIGHT) / (HEIGHT * 0.9)) + 1))
    step = (height - HEIGHT) / max(1, stops - 1)
    folder = out / "walk"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.jpg"):
        old.unlink()
    fold = page.evaluate("[...document.querySelectorAll('h1, button, a')].map(e => (e.innerText || '').trim().replace(/\\s+/g, ' '))")
    page.evaluate("__dcMotion.step()")
    for i in range(stops):
        if i:
            # Real wheel events: smooth-scroll libraries ignore scrollTo.
            for _ in range(6):
                page.mouse.wheel(0, step / 6)
                page.wait_for_timeout(45)
                page.evaluate("__dcMotion.step()")
        page.wait_for_timeout(650)
        page.evaluate("__dcMotion.step()")
        page.screenshot(path=str(folder / f"{i + 1:02d}.jpg"), type="jpeg", quality=82)
    motion = page.evaluate("__dcMotion.result()")
    motion["h1"] = page.evaluate("(document.querySelector('h1')?.innerText || '').trim()")
    reached = page.evaluate("scrollY + innerHeight")
    motion.update(stops=stops, texts=fold, pageHeight=height, reachedEnd=reached >= height - 40)
    ctx.close()
    return motion


def contact_sheet(folder: Path, dst: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    files = sorted(folder.glob("*.jpg"))
    cols = min(4, len(files))
    w, pad = 480, 14
    h = round(w * HEIGHT / WIDTH)
    rows = math.ceil(len(files) / cols)
    sheet = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + pad + 24) + pad), "#8a857d")
    d, font = ImageDraw.Draw(sheet), ImageFont.load_default(16)
    for i, f in enumerate(files):
        x, y = pad + (i % cols) * (w + pad), pad + (i // cols) * (h + pad + 24)
        d.text((x, y), f.stem, fill="white", font=font)
        sheet.paste(Image.open(f).convert("RGB").resize((w, h)), (x, y + 24))
    sheet.save(dst, quality=84)


def columns(src: Path, dst: Path) -> None:
    """A phone page is a ribbon nobody can read. Cut it into columns, side by side."""
    from PIL import Image

    im = Image.open(src).convert("RGB")
    w = 390
    im = im.resize((w, round(im.height * w / im.width)))
    n = min(10, max(1, round(im.height / 1500)))
    tall = math.ceil(im.height / n)
    sheet = Image.new("RGB", (n * (w + 16) + 16, tall + 32), "#8a857d")
    for i in range(n):
        sheet.paste(im.crop((0, i * tall, w, min(im.height, (i + 1) * tall))), (16 + i * (w + 16), 16))
    sheet.save(dst, quality=84)


# -------------------------------------------------------------------- fonts
def licence_of(text: str, url: str, full: str, copyright: str = "") -> str:
    t = f"{text} {url}".lower()
    if re.search(r"\btrial\b|\btest\b|unlicensed", f"{full} {t}", re.I):
        return "TRIAL file. Do not use"
    if re.search(r"open font licen|\bofl\b|scripts\.sil\.org|openfontlicense|apache", t):
        return "free (open licence)"
    if text or "all rights reserved" in copyright.lower():
        return "commercial or custom. Needs its own licence"
    return "not stated in the file"


def faces_in(css: str, base: str) -> list[dict]:
    """@font-face rules from a stylesheet on another domain, which the page itself may not read."""
    out = []
    for block in re.findall(r"@font-face\s*{([^}]*)}", css):
        name = re.search(r"font-family:\s*[\"']?([^;\"']+)", block)
        out += [{"family": name[1].strip(), "url": urllib.parse.urljoin(base, u)} for u in re.findall(r"url\(\s*[\"']?([^\"')]+)", block) if name]
    return out


def read_fonts(design: dict, bodies: dict, fetch) -> list[dict]:
    """The name in the CSS is often invented by the build tool. The name inside the file is real."""
    from fontTools.ttLib import TTFont

    declared: dict[str, set] = {}
    for f in design.get("faces", []):
        declared.setdefault(f["url"], set()).add(f["family"])
    found: dict[str, dict] = {}
    # Only files the page really downloaded: those are the ones in use.
    for url, body in bodies.items():
        blob = body or fetch(url)
        if not blob:
            continue
        try:
            font = TTFont(io.BytesIO(blob), lazy=True, fontNumber=0)
            n = {r.nameID: str(r).strip() for r in reversed(font["name"].names)}
        except Exception:
            continue
        family = n.get(16) or n.get(1) or n.get(4) or "?"
        # Variable files are often named after one cut ("X 96pt ExtraBold"). Then the CSS name is the clean one.
        family = next((c for c in declared.get(url, ()) if family.lower().startswith(c.lower() + " ") and "fvar" in font), family)
        e = found.setdefault(family, {"family": family, "designer": n.get(9), "foundry": n.get(8), "cuts": set(), "declared": set(),
                                      "variable": False, "kb": 0, "licence": licence_of(n.get(13, ""), n.get(14, ""), f"{family} {n.get(4, '')} {n.get(1, '')}", n.get(0, "")), "files": 0})
        e["cuts"].add(n.get(17) or n.get(2) or "Regular")
        e["declared"] |= declared.get(url, set())
        if "fvar" in font:
            e["variable"] = True
            for ax in font["fvar"].axes:
                e.setdefault("axes", {})[ax.axisTag] = [ax.minValue, ax.maxValue]
        e["kb"] += round(len(blob) / 1024)
        e["files"] += 1
    fonts = [{**e, "cuts": sorted(e["cuts"]), "declared": sorted(e["declared"])} for e in found.values()]
    for f in fonts:
        f["chars"] = sum(s["weight"] for s in design["fontStacks"]
                         if s["value"].split(",")[0].strip("\"' ") in {*f["declared"], f["family"]})
    return sorted(fonts, key=lambda f: -f["chars"])


# ------------------------------------------------------------------- assets
ROLES = {"background", "content", "logo", "icon", "decoration"}
EXT = {"image/jpeg": "jpg", "image/png": "png", "image/gif": "gif", "image/webp": "webp", "image/avif": "avif", "image/svg+xml": "svg"}


def save_assets(found: list[dict], out: Path, bodies: dict, fetch) -> list[dict]:
    root, seen, used, kept = out / "assets", {}, set(), []
    for a in found:
        # The list was made inside the page, so the page could have tampered with it.
        # Nothing in it may choose where a file goes.
        a = {**a, "role": a.get("role") if a.get("role") in ROLES else "content", "context": str(a.get("context") or ""),
             **{k: int(a[k]) if isinstance(a.get(k), (int, float)) else 0 for k in ("w", "h", "count")}}
        url, mime, blob = a.get("url"), "", b""
        if a.get("svg"):
            blob, mime = a["svg"].encode(), "image/svg+xml"
        elif url and url.startswith("data:"):
            head, _, data = url.partition(",")
            mime = head[5:].split(";")[0]
            try:
                blob = base64.b64decode(data + "===") if ";base64" in head else urllib.parse.unquote(data).encode()
            except ValueError:
                continue
        elif url and url.startswith("http"):
            blob = bodies.get(url) or fetch(url) or b""
        if not blob or blob[:200].lstrip()[:9].lower().startswith((b"<!doctype", b"<html")):
            continue
        digest = hashlib.sha1(blob).hexdigest()
        if digest in seen:
            seen[digest]["count"] += a["count"]
            continue
        ext = EXT.get(mime) or next((e for sig, e in ((b"\x89PNG", "png"), (b"\xff\xd8", "jpg"), (b"GIF8", "gif"), (b"RIFF", "webp")) if blob.startswith(sig)), None)
        ext = ext or ("avif" if b"ftypavif" in blob[:32] else "svg" if b"<svg" in blob[:600] else "bin")
        if ext == "bin":
            continue
        base = re.sub(r"[^a-z0-9]+", "-", (a.get("context") or Path(urllib.parse.urlparse(url or "").path).stem or a["role"]).lower()).strip("-")[:42] or a["role"]
        name, i = f"{base}.{ext}", 2
        while (a["role"], name) in used:
            name, i = f"{base}-{i}.{ext}", i + 1
        used.add((a["role"], name))
        (root / a["role"]).mkdir(parents=True, exist_ok=True)
        (root / a["role"] / name).write_bytes(blob)
        seen[digest] = {"role": a["role"], "file": f"assets/{a['role']}/{name}", "w": a["w"], "h": a["h"], "count": a["count"], "kb": round(len(blob) / 1024, 1)}
        kept.append(seen[digest])
    return kept


# ------------------------------------------------------------------- report
def write_report(d: dict, out: Path, url: str) -> None:
    m, f, t = [], d["feel"], d["feel"]["texture"]
    w = m.append
    cell = lambda v: str(v).replace("|", "\\|")

    def table(head, rows):
        if rows:
            m.extend(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(cell(c) for c in r) + " |" for r in rows), ""])

    w(f"# {d['title'] or url}\n")
    w(f"Source: {url}  \nCaptured: {time.strftime('%Y-%m-%d')}, {WIDTH}px wide, page is {d['pageHeight']}px tall  \nBuilt with: {', '.join(d['stack']) or 'nothing recognisable'}\n")
    w("![walk](walk.jpg)\n")

    w("## At a glance\n")
    h1 = f["h1"]
    rows = [("Headline", f"{h1['px']}px, weight {h1['weight']}, line height {h1['lineHeight'] or 'normal'}, tracking {h1['letterSpacingEm']}em, {h1['align']}" if h1 else "no h1"),
            ("Section padding", f"{f['sectionPadding']['median']}px typical, {f['sectionPadding']['max']}px at most" if f["sectionPadding"]["max"] else "none on the sections themselves, the space comes from margins or gaps"),
            ("Empty width beside the widest text", f"{f['edgeAirPct']}%"),
            ("Texture", ", ".join(f"{v} {k}" for k, v in (("gradients", t["gradients"]), ("blurred layers", t["blurred"]), ("glass layers", t["glass"]), ("masks", t["masks"]), ("tiled images (often grain)", t["repeatingImages"]), ("SVG noise filters", t["svgNoise"])) if v) or "flat"),
            ("Blend modes", ", ".join(t["blendModes"]) or "none")]
    if f["footer"]:
        rows.append(("Footer", f"{f['footer']['heightPx']}px tall, {f['footer']['links']} links"))
    table(["", ""], rows)

    w("## Type\n")
    if d["fonts"]:
        w("Names read from the font files, not from the CSS.\n")
        rows = []
        for x in d["fonts"]:
            cuts = "variable" + (f" ({', '.join(f'{k} {a:g}–{b:g}' for k, (a, b) in x['axes'].items())})" if x.get("axes") else "") if x["variable"] else ", ".join(x["cuts"][:5])
            alias = [n for n in x["declared"] if n.lower() != x["family"].lower()]
            rows.append((x["family"], cuts, x["designer"] or x["foundry"] or "", x["licence"], x["chars"], ", ".join(f"`{n}`" for n in alias[:2])))
        table(["Font", "Cuts", "By", "Can you use it?", "Letters set in it", "Name in the CSS"], rows)
    else:
        w("No webfont files were readable. Stacks used: " + "; ".join(f"`{s['value'][:80]}`" for s in d["fontStacks"][:3]) + "\n")
    if d["bigType"]:
        w("Headings, largest first:\n")
        table(["Size · weight · line height · tracking · font", "Uses", "For example"], [(s["value"], s["uses"], s["sample"][:50]) for s in d["bigType"]])
    w("All sizes, most visible text first:\n")
    table(["Size · weight · line height · tracking", "Letters"], [(s["value"], s["weight"]) for s in d["typeScale"]])

    w("## Colour\n")
    table(["Text", "Letters"], [(c["hex"], c["weight"]) for c in d["textColors"][:8]])
    page_area = WIDTH * d["pageHeight"] / 1000
    table(["Surface", "Share of the page (boxes inside boxes count twice)"], [(c["hex"][:160], f"{min(999, c['weight'] / page_area * 100):.0f}%") for c in d["bgColors"][:10]])
    if d["actions"]:
        w("Buttons and filled links. The accent lives here:\n")
        table(["Fill / text / radius / padding", "Uses"], [(a["value"], a["weight"]) for a in d["actions"]])

    w("## Shape and space\n")
    for key, name in (("radii", "Radii"), ("gaps", "Gaps"), ("borders", "Borders"), ("containerWidths", "Container widths")):
        if d[key]:
            w(f"- **{name}:** " + ", ".join(f"`{x['value']}` ×{x['weight']}" for x in d[key]))
    w("")
    if d["shadows"]:
        w("Shadows:\n")
        m.extend(["```css", *(f"box-shadow: {x['value']}; /* ×{x['weight']} */" for x in d["shadows"]), "```", ""])

    mo = d["motion"]
    w("## Motion\n")
    if mo["travel"]:
        w("Moves differently from the page while scrolling (1 = normal, 0 = pinned, 0.5 = half speed, below 0 = the other way):\n")
        table(["Speed", "Layer", "Size"], [(x["rate"], f"`{x['what']}`", x["size"]) for x in mo["travel"]])
    if mo["observed"]:
        w("Animations seen running:\n")
        table(["Kind", "Time", "Curve", "Stops", "Delay", "On"],
              [(a["kind"] + (" loop" if a["loop"] else "") + (", scroll-linked" if a.get("scrollLinked") else ""), f"{a['ms']}ms" if isinstance(a["ms"], (int, float)) else a["ms"], f"`{a['easing'][:60]}`",
                " → ".join(x[:90] for x in a["steps"]) or a["name"] or "", ", ".join(map(str, a["delays"][:6])) + "ms" if any(a["delays"]) else "", f"`{a['targets'][0]}` ×{a['count']}") for a in mo["observed"][:12]])
    if mo["declared"]:
        w("Transitions declared: " + ", ".join(f"`{x['value']}` ×{x['count']}" for x in mo["declared"][:6]) + "\n")
    if d["hoverRules"]:
        w("What hover changes:\n")
        m.extend(["```css", *(f"{h['selector']} {{ {h['css']} }}" for h in d["hoverRules"][:12]), "```", ""])
    if not (mo["travel"] or mo["observed"] or mo["declared"]):
        w("Nothing moves. The page is still.\n")

    if d["assets"]:
        w("## Images by job\n")
        roles: dict[str, list] = {}
        for a in d["assets"]:
            roles.setdefault(a["role"], []).append(a)
        for role, items in roles.items():
            items.sort(key=lambda a: -a["w"] * a["h"])
            w(f"- **{role}** ({len(items)}): " + ", ".join(f"[{Path(a['file']).name}]({a['file']}) {a['w']}×{a['h']}" for a in items[:6]) + (" …" if len(items) > 6 else ""))
        w("\nThese belong to the site. Study them, don't ship them.\n")

    mb, mf = d["mobile"], d["mobile"]["feel"]
    w("## On a phone\n")
    w(f"- Page is {mb['pageHeight']}px tall at {mb['viewportWidth']}px wide")
    if mf["h1"]:
        w(f"- Headline {mf['h1']['px']}px (desktop {h1['px'] if h1 else '?'}px), {mf['h1']['align']}")
    if mf["sectionPadding"]["max"]:
        w(f"- Section padding {mf['sectionPadding']['median']}px (desktop {f['sectionPadding']['median']}px)")
    w("- Sizes in use: " + ", ".join(f"`{s['value']}`" for s in mb["typeScale"][:5]) + "\n")

    names = d["cssVariables"]
    if names:
        shown = {k: d["cssVariableHex"].get(k, v) for k, v in names.items() if not re.match(r"--(tw|radix|framer|wp|un|_)", k)}
        # Colours first, then the rest of what makes a look. Layout plumbing stays in the JSON.
        useful = [k for k in shown if k in d["cssVariableHex"]][:36]
        useful += [k for k in shown if k not in useful and re.search(r"font|radius|shadow|ease|duration|tracking|leading|text-", k)][:60 - len(useful)]
        w(f"## Tokens the authors named\n\n{len(names)} variables, {len(useful)} shown. The rest are in `design.json`.\n")
        m.extend(["```css", *(f"{k}: {shown[k][:120]};" for k in useful), "```", ""])

    warn = list(d["warnings"])
    if warn:
        w("## What this capture missed\n")
        m.extend(f"- {x}" for x in warn)
    (out / "report.md").write_text("\n".join(m) + "\n")


# --------------------------------------------------------------------- main
def desk(url: str, out: Path, quick: bool) -> dict:
    """The full page, frozen and fully revealed: numbers, fonts, images, offline copy."""
    with browser() as (_, b):
        ctx = desktop(b)
        responses: dict[str, object] = {}
        ctx.on("response", lambda r: responses.setdefault(r.url, r) if r.request.resource_type in ("font", "image", "stylesheet") else None)
        page = open_page(ctx, url)
        d = run_js(page, "reveal.js", "tokens.js", tail="")
        d["warnings"], d["assets"] = [], []

        def body(u):
            if is_private(u) and not is_private(url):
                return None
            try:
                return responses[u].body() if u in responses else None
            except Exception:
                return None

        def fetch(u):
            if is_private(u) and not is_private(url):
                return None
            try:
                r = ctx.request.get(u, headers={"Referer": url}, timeout=20000)
                return r.body() if r.ok else None
            except Exception:
                return None

        for u, r in list(responses.items()):
            if r.request.resource_type == "stylesheet" and urllib.parse.urlparse(u).netloc != urllib.parse.urlparse(page.url).netloc:
                d["faces"] += faces_in((body(u) or b"").decode("utf-8", "replace"), u)
        d["fonts"] = read_fonts(d, {u: body(u) for u, r in responses.items() if r.request.resource_type == "font"}, fetch)
        full_shot(page, out / "desktop.png")
        if not quick:
            found = run_js(page, "assets.js", tail="")["assets"]
            d["assets"] = save_assets(found, out, {a["url"]: body(a["url"]) for a in found if a.get("url") in responses}, fetch)
            try:
                mhtml = ctx.new_cdp_session(page).send("Page.captureSnapshot", {"format": "mhtml"})["data"]
                (out / "page.mhtml").write_bytes(mhtml.encode())
            except Exception as e:
                d["warnings"].append(f"No offline copy: {str(e).splitlines()[0]}")
    return d


def handset(url: str, out: Path) -> dict:
    with browser() as (p, b):
        page = open_page(phone(p, b), url)
        m = run_js(page, "reveal.js", "tokens.js", tail="")
        if full_shot(page, out / "mobile.png"):
            columns(out / "mobile.png", out / "phone.jpg")
    return {k: m[k] for k in ("viewportWidth", "pageHeight", "feel", "typeScale", "gaps")}


def stroll(url: str, out: Path) -> dict:
    with browser() as (_, b):
        motion = walk(b, url, out)
    contact_sheet(out / "walk", out / "walk.jpg")
    return motion


def capture(url: str, out: Path, quick: bool) -> None:
    t0 = time.time()
    keep_local(out)
    print(f"▸ {url}", flush=True)
    # Three visits at once, each in its own browser: walking, measuring, phone.
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(stroll, url, out), pool.submit(desk, url, out, quick), pool.submit(handset, url, out)]
        motion, d, mobile = (j.result() for j in jobs)
    d["motion"], d["mobile"] = motion, mobile

    if motion["h1"] and d["h1"] and motion["h1"].split() != d["h1"].split() or [t for t in d["foldText"][:14] if t not in motion["texts"]]:
        d["warnings"].append("The first screen said different things on two visits. The site is probably running an A/B test, or its text changes by itself, so the pictures and the layers may show different versions.")
    if not motion["reachedEnd"]:
        d["warnings"].append("Scrolling did not reach the end of the page, so the last screens in the walk may be missing.")
    if "canvas" in d["stack"] or "Three.js" in d["stack"]:
        d["warnings"].append("The page draws on a canvas. Its look is in the screenshots, but not how it is drawn.")
    if not d["cssVariables"] and not d["faces"]:
        d["warnings"].append("The stylesheets are on another domain and could not be read. Sizes and colours are measured from the page and are right; hover rules and variables are missing.")
    (out / "design.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    write_report(d, out, url)
    print(f"✓ {out}/report.md  ({time.time() - t0:.0f}s, {motion['stops']} screens, {len(d['fonts'])} fonts, {len(d['assets'])} assets)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="+")
    ap.add_argument("--out", type=Path, default=Path("design-refs"), help="folder for captures (default ./design-refs)")
    ap.add_argument("--slug", help="folder name, when there is one URL")
    ap.add_argument("--quick", action="store_true", help="skip images and the offline copy")
    a = ap.parse_args()
    failed = 0
    for u in a.url:
        url = norm_url(u)
        try:
            capture(url, a.out / ((len(a.url) == 1 and a.slug) or slug_for(url)), a.quick)
        except SystemExit as e:  # one dead site should not stop the rest
            print(e, file=sys.stderr)
            failed += 1
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
