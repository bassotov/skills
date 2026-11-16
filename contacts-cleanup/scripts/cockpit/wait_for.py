#!/usr/bin/env python3
"""Block until the user submits a task in the cockpit, then print the event and exit 0.

Run it IN THE BACKGROUND from the agent so the agent is re-invoked the moment the
user presses Submit — the user never has to type "done".

    python3 wait_for.py --workspace ~/ContactsCleanup --name icloud-triage [--timeout 7200]
    python3 wait_for.py --workspace ~/ContactsCleanup --any
"""
import argparse, json, os, sys, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--workspace", default=os.path.expanduser("~/ContactsCleanup"))
ap.add_argument("--name", help="task name (deck/review/gallery name)")
ap.add_argument("--any", action="store_true", help="return on any new submit")
ap.add_argument("--timeout", type=int, default=7200, help="seconds (default 2h)")
a = ap.parse_args()
if not a.name and not a.any:
    sys.exit("--name or --any required")

ev_dir = Path(os.path.expanduser(a.workspace)) / "events"
ev_dir.mkdir(parents=True, exist_ok=True)
seen = {p.name for p in ev_dir.glob("*.json")}
deadline = time.time() + a.timeout
while time.time() < deadline:
    for p in sorted(ev_dir.glob("*.json")):
        if p.name in seen:
            continue
        seen.add(p.name)
        try:
            ev = json.loads(p.read_text())
        except Exception:
            continue
        if a.any or ev.get("name") == a.name:
            print(json.dumps(ev, ensure_ascii=False))
            sys.exit(0)
    time.sleep(1.5)
print(json.dumps({"timeout": True, "name": a.name}))
sys.exit(2)
