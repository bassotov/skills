#!/usr/bin/env -S uv run --quiet
# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright>=1.49", "pillow>=10"]
# ///
"""Take one part of a page apart and show how it is made.

  layers.py URL                          the first screen
  layers.py URL --at "section.pricing"   any element, by CSS selector
  layers.py URL --at "text=Simple pricing" --up 2     by its text, then 2 parents up
  layers.py URL --scroll 2400            the screen after scrolling 2400px (pinned scenes, shrunken navs)
  layers.py URL --mobile                 the same part on a phone

Writes to design-refs/<site>/layers/<name>/:
  region.png     what it looks like
  exploded.png   the sheets it is made of, pulled apart
  NN-*.png       every sheet alone, on transparency
  layers.md      each sheet: size, how it sits in the one below, the CSS that matters
"""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

from common import JS, WIDTH, browser, desktop, die, keep_local, norm_url, open_page, phone, run_js, slug_for


def paint_order(ctx, page) -> dict:
    """{(data-dc id, pseudo): order} straight from the browser's own paint list."""
    cdp = ctx.new_cdp_session(page)
    snap = cdp.send("DOMSnapshot.captureSnapshot", {"computedStyles": [], "includePaintOrder": True})
    s, doc = snap["strings"], snap["documents"][0]
    nodes, layout = doc["nodes"], doc["layout"]
    pseudo = dict(zip(nodes["pseudoType"]["index"], nodes["pseudoType"]["value"]))
    order = {}
    for i, node in enumerate(layout["nodeIndex"]):
        owner = nodes["parentIndex"][node] if node in pseudo else node
        attrs = nodes["attributes"][owner]
        for k in range(0, len(attrs), 2):
            if s[attrs[k]] == "data-dc":
                key = (s[attrs[k + 1]], "::" + s[pseudo[node]] if node in pseudo else "")
                order.setdefault(key, layout["paintOrders"][i])
    return order


BIG_TEXT = 30  # px. From here on, words are part of the picture.


def tidy(layers: list[dict]) -> list[dict]:
    """Drop full-page fills that a later full-page fill hides, and exact repeats."""
    full = [i for i, l in enumerate(layers) if l["cover"] > 0.95 and l["why"] == ["fill"] and solid(l) and "clip-path" not in l["css"]]
    drop = set(full[:-1])
    return [l for i, l in enumerate(layers) if i not in drop]


def solid(l: dict) -> bool:
    return l["css"].get("background-color", "").startswith("rgb(") and l["opacity"] > 0.99


def weight(l: dict) -> float:
    """How much a layer deserves its own sheet. Zero means it rides on the sheet below."""
    why = set(l["why"])
    if "text" in why:
        return 1.7 if l["fontPx"] >= BIG_TEXT and l["cover"] > 0.004 else 0
    look = {"gradient": 3, "image": 3, "glass": 3, "img": 3, "video": 3, "canvas": 3, "picture": 3, "shadow": 2, "border": 1, "fill": 1, "svg": 1}
    w = sum(v for k, v in look.items() if k in why)
    w += 2 * any(k in l["css"] for k in ("mask-image", "filter", "mix-blend-mode", "clip-path"))
    return w * min(l["cover"], 0.6) ** 0.5 if l["cover"] >= 0.02 else 0


def kin(a: dict, b: dict) -> bool:
    """Same kind of thing in nearly the same place (stacked cards, words of one headline)."""
    if "text" in a["why"] and "text" in b["why"]:
        return a["fontPx"] == b["fontPx"]
    if a["cover"] > 0.95 or b["cover"] > 0.95:
        return False
    near = all(abs(a[k] - b[k]) < 60 for k in ("x", "y")) and all(abs(a[k] - b[k]) < 120 for k in ("w", "h"))
    return near and a["why"] == b["why"]


def sheets_from(layers: list[dict], limit: int) -> list[list[dict]]:
    """Cut the paint order into at most `limit` runs. Each run starts at a layer that
    matters; the small things painted after it stay with it. Stacked back up, the
    sheets give the original picture."""
    lead: dict[int, float] = {}  # position of a sheet's first layer -> how much it matters
    last = None
    for i, l in enumerate(layers):
        w = weight(l)
        if not w:
            continue
        if last is not None and kin(layers[last], l):
            lead[first] = max(lead[first], w)
        else:
            first = i
            lead[i] = w
        last = i
    cuts = sorted(sorted(lead, key=lead.get, reverse=True)[:limit])
    if not cuts or cuts[0] != 0:
        cuts = [0] + (cuts if len(cuts) < limit else [c for c in cuts if c != min(cuts, key=lead.get)])
    return [layers[c:n] for c, n in zip(cuts, cuts[1:] + [len(layers)])]


def sits_in(l: dict, below: list[dict]) -> str:
    """Measure a layer against the closest earlier layer that holds it."""
    hosts = [b for b in below if b["cover"] < 0.95 and "text" not in b["why"] and b["w"] * b["h"] > l["w"] * l["h"] and b["x"] <= l["x"] + 1 and b["y"] <= l["y"] + 1
             and b["x"] + b["w"] >= l["x"] + l["w"] - 1 and b["y"] + b["h"] >= l["y"] + l["h"] - 1]
    if not hosts:
        return ""
    # A real parent beats something that merely happens to lie behind.
    hosts = [b for b in hosts if b["dc"] in l["inside"]] or hosts
    b = min(hosts, key=lambda b: b["w"] * b["h"])
    t, r, bo, le = l["y"] - b["y"], b["x"] + b["w"] - l["x"] - l["w"], b["y"] + b["h"] - l["y"] - l["h"], l["x"] - b["x"]
    where = f"{t}px on all sides" if t == r == bo == le else f"{t} from its top, {r} from its right, {bo} from its bottom, {le} from its left"
    return f"Sits inside `{b['el']}`: {where}."


def label(l: dict, run: list[dict] | None = None) -> str:
    """A caption a person would write."""
    c, why = l["css"], l["why"]
    if "text" in why:
        words = " ".join(x["text"] for x in (run or [l]) if "text" in x["why"] and x["fontPx"] == l["fontPx"])
        return f"Text: “{words[:38].strip()}{'…' if len(words) > 38 else ''}”"
    radius = c.get("border-radius", "").split(" ")[0]
    family = [x for x in (run or []) if x is not l and weight(x) and kin(l, x)]
    look = next((w for k, w in (("video", "Video"), ("canvas", "Canvas"), ("img", "Image"), ("picture", "Image"), ("svg", "Drawing")) if k in why), "")
    if not look:
        flat = "image" in why or "gradient" in why
        if "image" in why and ("mix-blend-mode" in c or l["opacity"] < 0.5):
            look = "Texture"
        elif "gradient" in why and "mask-composite" in c:
            look = "Gradient edge"
        elif "gradient" in why and not {"border", "shadow", "fill"} & set(why):
            look = "Gradient"
        elif "glass" in why:
            look = "Glass bar" if l["h"] < 120 else "Glass panel"
        elif l["cover"] > 0.95:
            look = "Background" + (" image" if "image" in why else " gradient" if flat else "")
        else:
            look = "Panel"
    if family:
        look = f"{len(family) + 1} stacked {look.lower()}s"
    bits = [look]
    if radius and radius != "0px":
        bits.append("round" if radius.endswith("e+07px") or radius in ("50%", "9999px") else f"radius {radius}")
    if "shadow" in why:
        bits.append("shadow")
    if "mask-image" in c and "mask-composite" not in c:
        bits.append("masked")
    blur = re.search(r"blur\([^)]*\)", c.get("filter", ""))
    if blur:
        bits.append(blur.group())
    if "mix-blend-mode" in c:
        bits.append(c["mix-blend-mode"])
    if l["opacity"] < 0.99:
        bits.append(f"{round(l['opacity'] * 100)}%")
    return ", ".join(bits[:4])


def explode(b, sheets: list[dict], out: Path, w: int, h: int, bg: str) -> None:
    """Draw the sheets pulled apart, with a caption for each."""
    from PIL import Image, ImageChops, ImageStat

    n, scale = len(sheets), 640 / max(w, h * 1.1)
    sw, sh, gap = w * scale, h * scale, 165
    # Pale sheets vanish on a pale table and dark ones on a dark table.
    dark = ImageStat.Stat(Image.open(out / "region.png").convert("L")).mean[0] < 90
    table, ink, soft = ("#3b3732", "#f6f2ec", "#b9afa4") if dark else ("#efebe4", "#231f1b", "#756d64")
    edge = "rgb(255 255 255/.34)" if dark else "rgb(35 31 27/.24)"
    planes = "".join(f'<div class="p" style="transform:translateZ({i * gap}px)"><img src="{s["file"]}"><i></i></div>' for i, s in enumerate(sheets))
    notes = ""
    for s in sheets:
        l = s["head"]
        size = "whole page" if l["h"] > h * 1.5 and l["w"] >= w * 0.95 else f'{l["w"]} × {l["h"]}'
        if s["riders"]:
            size += f' and {s["riders"]} smaller thing' + "s" * (s["riders"] > 1)
        notes += f'<li><strong>{html.escape(label(l, s["run"]))}</strong><span>{size}</span></li>'
    H = int(n * gap + sh * 1.4 + sw * 0.7) + 500
    doc = f"""<!doctype html><meta charset=utf-8><style>
*{{box-sizing:border-box;margin:0}}body{{width:1300px;height:{H}px;background:{table};color:{ink};font:16px/1.35 ui-sans-serif,-apple-system,"Segoe UI",Roboto,sans-serif;position:relative;overflow:hidden}}
.s{{width:900px;height:100%;display:grid;place-items:center;perspective:6000px}}
.st{{position:relative;width:{sw:.0f}px;height:{sh:.0f}px;transform-style:preserve-3d;transform:translateY({(n - 1) * gap * 0.4:.0f}px) rotateX(58deg) rotateZ(-32deg)}}
.p{{position:absolute;inset:0;border-radius:6px;outline:1px solid {edge}}}.p:first-child{{background:{bg}}}
.p img{{width:100%;height:100%;display:block;border-radius:6px}}
.p i{{position:absolute;right:0;bottom:0;width:1px;height:1px}}
ol{{list-style:none;padding:0}}li{{position:absolute;left:950px;width:320px;padding-top:9px;border-top:1px solid {edge}}}li::before{{content:"";position:absolute;right:100%;top:-1px;height:1px;background:{edge};width:var(--lead)}}
strong{{display:block;font-weight:600;text-wrap:balance}}span{{color:{soft};font-size:14px}}</style>
<div class=s><div class=st>{planes}</div></div><ol>{notes}</ol>
<script>const c=[...document.querySelectorAll('.p i')].map(e=>e.getBoundingClientRect());document.querySelectorAll('li').forEach((l,i)=>{{l.style.top=c[i].top+'px';l.style.setProperty('--lead',950-c[i].left-6+'px')}})</script>"""
    f = (out / "_exploded.html").resolve()
    f.write_text(doc)
    pg = b.new_page(viewport={"width": 1300, "height": H}, device_scale_factor=2)
    pg.goto(f.as_uri())
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(out / "exploded.png"))
    pg.close()
    f.unlink()
    im = Image.open(out / "exploded.png").convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, im.getpixel((2, 2)))).point(lambda v: 255 if v > 6 else 0).getbbox()
    if box:
        m = 90
        im.crop((0, max(0, box[1] - m), im.width, min(im.height, box[3] + m))).save(out / "exploded.png", optimize=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--at", help='CSS selector or "text=…" of the part to take apart (default: the first screen)')
    ap.add_argument("--up", type=int, default=0, help="go this many parents up from --at")
    ap.add_argument("--scroll", type=int, help="scroll this far first, then take that screen apart")
    ap.add_argument("--name", help="folder name for this part")
    ap.add_argument("--mobile", action="store_true")
    ap.add_argument("--sheets", type=int, default=9, help="at most this many sheets (default 9)")
    ap.add_argument("--width", type=int, default=WIDTH)
    ap.add_argument("--out", type=Path, default=Path("design-refs"))
    ap.add_argument("--slug")
    a = ap.parse_args()
    url = norm_url(a.url)
    name = a.name or (f"scroll-{a.scroll}" if a.scroll and not a.at else "first-screen" if not a.at else re.sub(r"[^a-z0-9]+", "-", a.at.lower()).strip("-")[:40])
    out = a.out / (a.slug or slug_for(url)) / "layers" / (name + ("-mobile" if a.mobile else ""))

    with browser() as (p, b):
        ctx = phone(p, b) if a.mobile else desktop(b, a.width)
        page = open_page(ctx, url)
        run_js(page, "reveal.js", keep_fixed=bool(a.scroll))
        if a.scroll:
            page.evaluate("y=>scrollTo(0,y)", a.scroll)
            page.wait_for_timeout(1200)
        top = page.evaluate("scrollY")
        vw, vh = page.viewport_size["width"], page.viewport_size["height"]
        if a.at:
            loc = page.locator(a.at).first
            if not loc.count():
                die(f"nothing on the page matches {a.at!r}")
            for _ in range(a.up):
                loc = loc.locator("xpath=..")
            r = loc.evaluate("e=>{const r=e.getBoundingClientRect();return [r.left+scrollX,r.top+scrollY,r.width,r.height]}")
            if r[2] < 2 or r[3] < 2:
                die(f"{a.at!r} is hidden at this screen size" + (". That's a finding: the site drops it on phones" if a.mobile else ""))
            pad = 40
            x0, y0 = max(0, r[0] - pad), max(0, r[1] - pad)
            region = {"x": x0, "y": y0, "w": min(vw, r[0] + r[2] + pad) - x0, "h": min(r[1] + r[3] + pad, page.evaluate("document.documentElement.scrollHeight"), y0 + 2400) - y0}
        else:
            region = {"x": 0, "y": top, "w": vw, "h": vh}
        region = {k: round(v) for k, v in region.items()}

        layers = page.evaluate((JS / "layers.js").read_text(), region)
        for l in layers:  # made inside the page, so make sure numbers are numbers
            for k in ("x", "y", "w", "h", "cover", "opacity", "tilt", "fontPx"):
                l[k] = l[k] if isinstance(l.get(k), (int, float)) else 0
        order = paint_order(ctx, page)
        for i, l in enumerate(layers):
            l["paint"] = order.get((l["dc"], l["pseudo"]), i)
        layers = tidy(sorted(layers, key=lambda l: l["paint"]))
        if not layers:
            die("nothing is painted there")
        keep_local(out.parent.parent)
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob("*.png"):
            old.unlink()
        clip = {"x": region["x"], "y": region["y"], "width": region["w"], "height": region["h"]}
        # A scrolled screen is photographed as it stands. Anything else comes from the full page.
        still = not a.scroll
        if a.scroll:
            clip["y"] -= top
            if clip["y"] < 0 or clip["y"] + clip["height"] > vh:
                die(f"that part isn't fully on screen at --scroll {a.scroll}")
        page.screenshot(path=str(out / "region.png"), clip=clip, full_page=still)
        floors = [l for l in layers if l["cover"] > 0.9 and solid(l)]
        bg = floors[-1]["css"]["background-color"] if floors else "rgb(255, 255, 255)"

        # Show one run at a time. visibility (not display) keeps every box where it was.
        page.add_style_tag(content="""
html,body{background:transparent!important}
html[data-dcx] *,html[data-dcx] *::before,html[data-dcx] *::after{visibility:hidden!important;transition:none!important}
html[data-dcx] [data-dcs],html[data-dcx] svg[data-dcs] *{visibility:visible!important}
html[data-dcx] [data-dcb]::before,html[data-dcx] [data-dca]::after{visibility:visible!important}""")
        page.evaluate("document.documentElement.setAttribute('data-dcx','')")
        sheets = []
        for run in sheets_from(layers, a.sheets):
            page.evaluate("""run=>{for(const k of ['dcs','dcb','dca'])document.querySelectorAll(`[data-${k}]`).forEach(e=>e.removeAttribute('data-'+k));
for(const [id,p] of run){const e=document.querySelector(`[data-dc="${id}"]`);e&&e.setAttribute(p==='::before'?'data-dcb':p==='::after'?'data-dca':'data-dcs','')}}""",
                          [[l["dc"], l["pseudo"]] for l in run])
            head = max(run, key=weight) if any(weight(l) for l in run) else run[0]
            file = f"{len(sheets) + 1:02d}-{re.sub(r'[^a-z0-9]+', '-', label(head, run).lower()).strip('-')[:36]}.png"
            page.screenshot(path=str(out / file), clip=clip, full_page=still, omit_background=True)
            sheets.append({"file": file, "head": head, "riders": len(run) - 1, "run": run})
        explode(b, sheets, out, region["w"], region["h"], bg)

    # ---- layers.md
    md = [f"# {name}: how it is made", "", f"Source: {url}  ", f"Region: {region['w']} × {region['h']} at x {region['x']}, y {region['y']}"
          + (" (phone)" if a.mobile else f" ({a.width}px wide window)") + f"  \nPage colour: `{bg}`", "",
          "![exploded](exploded.png)", "", "Sheets from back to front. x and y are measured from the region's top-left corner.", ""]
    seen: list[dict] = []
    for i, s in enumerate(sheets):
        md += [f"## {i + 1}. {label(s['head'], s['run'])}", "", f"![]({s['file']})", ""]
        big = [l for l in sorted(s["run"], key=weight, reverse=True) if weight(l) and "text" not in l["why"]][:5]
        for l in big:
            size = "whole page" if l["h"] > region["h"] * 1.5 and l["cover"] > 0.9 else f"{l['w']} × {l['h']} at x {l['x']}, y {l['y']}"
            lean = f" Tilted {l['tilt']}°." if l["tilt"] else ""
            md += [f"**`{l['el']}`** {size}.{lean} {sits_in(l, seen)}".rstrip(), ""]
            if l["css"]:
                md += ["```css", *(f"{k}: {v};" for k, v in l["css"].items()), "```", ""]
            seen.append(l)
        # One line per text style, not per word: animated headlines split every word into a span.
        styles: dict[tuple, list[dict]] = {}
        for l in s["run"]:
            if "text" in l["why"]:
                styles.setdefault((l["css"]["font"], l["css"]["color"], l["css"].get("letter-spacing", "0")), []).append(l)
        top = sorted(styles.items(), key=lambda kv: -kv[1][0]["fontPx"])[:5]
        for (font, color, ls), ls_ in top:
            md.append(f"- `{font}`, `{color}`, tracking `{ls}`, at x {ls_[0]['x']}, y {ls_[0]['y']}{', tilted ' + str(ls_[0]['tilt']) + '°' if ls_[0]['tilt'] else ''}: “{' '.join(l['text'] for l in ls_)[:90]}”")
        rest = len(s["run"]) - len(big) - sum(len(v) for _, v in top)
        small: dict[str, list[dict]] = {}
        for l in s["run"]:
            if "text" not in l["why"] and l not in big:
                small.setdefault(f"{l['el'].split('.')[0]} {l['w']}×{l['h']}", []).append(l)
        for k, v in small.items():
            if len(v) >= 3:  # a row of the same small thing is usually a technique (faces, stars, dots)
                xs = [x["x"] for x in v[:2]]
                md.append(f"- {len(v)} × `{k}`, first at x {v[0]['x']}, y {v[0]['y']}" + (f", every {abs(xs[1] - xs[0])}px" if v[0]["y"] == v[1]["y"] else ""))
        if rest > 0:
            md += ["", f"Plus {rest} smaller thing{'s' * (rest > 1)}, listed in `layers.json`."]
        md.append("")
    (out / "layers.md").write_text("\n".join(md))
    (out / "layers.json").write_text(json.dumps({"url": url, "region": region, "layers": layers}, indent=1))
    print(f"✓ {len(sheets)} sheets from {len(layers)} painted things → {out}")
    for i, s in enumerate(sheets):
        print(f"  {i + 1}. {label(s['head'], s['run'])}  {s['head']['w']}×{s['head']['h']}  {s['head']['el'][:60]}")


if __name__ == "__main__":
    main()
