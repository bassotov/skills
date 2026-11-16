#!/usr/bin/env python3
"""Make import-ready files for icloud.com/contacts from a .vcf (for when the Mac doesn't sync and iCloud must be replaced).

icloud.com rejects big imports ("Could Not Import Some Contacts"): a 37 MB file with cards up to 750 KB failed.
This shrinks every photo to <=320 px JPEG q70 (cards end up <= ~85 KB) and splits into files of --per cards (~2 MB),
plus a no-photo fallback file.

    icloud_import_files.py --workspace W --vcf clean.vcf [--out ~/Downloads/contacts-import] [--per 85]
User then: icloud.com/contacts -> Cmd-A -> Delete, then Import each part in order (wait for the count each time).
"""
import argparse, base64, os, re, subprocess, tempfile
from pathlib import Path


def fold(line):
    out = [line[:75]]; line = line[75:]
    while line:
        out.append(" " + line[:74]); line = line[74:]
    return "\r\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default="~/ContactsCleanup")
    ap.add_argument("--vcf", required=True)
    ap.add_argument("--out", default="~/Downloads/contacts-import")
    ap.add_argument("--per", type=int, default=85)
    a = ap.parse_args()
    out = Path(os.path.expanduser(a.out)); out.mkdir(parents=True, exist_ok=True)
    s = Path(os.path.expanduser(a.vcf)).read_text(encoding="utf-8").replace("\r\n", "\n")
    cards = re.findall(r"BEGIN:VCARD.*?END:VCARD", s, re.S)
    tmp = tempfile.mkdtemp()
    full, bare, fails = [], [], 0
    for i, c in enumerate(cards):
        k, kb = [], []
        for l in re.sub(r"\n[ \t]", "", c).split("\n"):
            if re.match(r"(item\d+\.)?PHOTO[;:]", l, re.I):
                try:
                    src, dst = os.path.join(tmp, f"{i}.in"), os.path.join(tmp, f"{i}.jpg")
                    Path(src).write_bytes(base64.b64decode(l.split(":", 1)[1]))
                    subprocess.run(["sips", "-Z", "320", "-s", "format", "jpeg", "-s", "formatOptions", "70", src, "--out", dst],
                                   capture_output=True, check=True)
                    k.append(fold("PHOTO;ENCODING=b;TYPE=JPEG:" + base64.b64encode(Path(dst).read_bytes()).decode()))
                except Exception:
                    fails += 1
                continue
            k.append(fold(l)); kb.append(fold(l))
        full.append("\r\n".join(k)); bare.append("\r\n".join(kb))
    parts = []
    for n in range(0, len(full), a.per):
        p = out / f"contacts-part{n // a.per + 1}.vcf"
        p.write_text("\r\n".join(full[n:n + a.per]) + "\r\n", encoding="utf-8", newline="")
        parts.append(p)
    (out / "contacts-ALL-no-photos.vcf").write_text("\r\n".join(bare) + "\r\n", encoding="utf-8", newline="")
    big = max(len(x) for x in full) // 1024 if full else 0
    print(f"{len(cards)} cards -> {len(parts)} parts in {out} (largest card {big} KB, {fails} photos dropped)")
    for p in parts:
        print(f"  {p.name}: {p.read_text(encoding='utf-8').count('BEGIN:VCARD')} cards, {p.stat().st_size // 1024} KB")
    print("  contacts-ALL-no-photos.vcf: fallback if a part still fails")


if __name__ == "__main__":
    main()
