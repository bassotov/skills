#!/usr/bin/env python3
"""Export every contact from macOS Contacts.app to <workspace>/snapshot/contacts-<ts>.json (read-only).

    export.py [--workspace W] [--with-photos] [--out FILE]

Uses export.js (JXA, bulk reads: ~4 s for 1000 cards). --with-photos adds hasImage per person (one extra call each, ~12 ms/card).
First run triggers a macOS Automation prompt; if denied, a friendly fix is printed.
"""
import argparse, json, sys, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C


def export_contacts(W, with_photos=False, out=None, quiet=False):
    C.check_macos()
    C.state(W, "busy", "Reading your contacts")
    rc, stdout, stderr = C.run_jxa(C.HERE / "export.js", ["--with-photos"] if with_photos else [], timeout=1800)
    if rc != 0 or not stdout.strip():
        C.state(W, "busy", "off")
        if C.permission_problem(stderr):
            C.die(C.permission_message())
        C.die("Could not read Contacts:\n" + (stderr.strip() or "(no output)"))
    data = json.loads(stdout)
    path = Path(out) if out else Path(W) / "snapshot" / ("contacts-%s.json" % C.ts())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = len(data)
    st = C.state_get(W)
    if not st.get("counts", {}).get("start"):
        C.state(W, "count", "start", n)
    C.state(W, "count", "now", n)
    C.state(W, "busy", "off")
    C.state(W, "log", "Read %d contacts" % n)
    if not quiet:
        ph = sum(1 for c in data if c["phones"]); em = sum(1 for c in data if c["emails"])
        none = sum(1 for c in data if not c["phones"] and not c["emails"])
        print("Exported %d contacts -> %s" % (n, path))
        print("  with a phone: %d   with an email: %d   with neither: %d" % (ph, em, none))
        if with_photos:
            print("  with a photo: %d" % sum(1 for c in data if c.get("hasImage")))
        nonlatin = sum(1 for c in data if any(ch.isalpha() and "LATIN" not in unicodedata.name(ch, "") for ch in (c.get("name") or "")))
        print("  with non-Latin names (Cyrillic, Arabic, CJK...): %d" % nonlatin)
        print("  your own card: %s" % ("found" if any(c.get("isMe") for c in data) else "not set (Contacts > Card > Make This My Card helps region detection)"))
    return path, data


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws_arg(ap)
    ap.add_argument("--with-photos", action="store_true", help="also record hasImage per person (slower)")
    ap.add_argument("--out", help="write the snapshot here instead of <workspace>/snapshot/")
    a = ap.parse_args()
    export_contacts(C.ws_path(a.workspace), a.with_photos, a.out)


if __name__ == "__main__":
    main()
