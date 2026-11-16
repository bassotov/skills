#!/usr/bin/env python3
"""Update the journey state that the cockpit renders (W/state.json). Atomic writes.

    state.py init                              # write the default journey (phases from PHASES below)
    state.py phase <key> <status> ["summary"]   # todo|active|waiting_user|done|skipped
    state.py task <key> <deck|review|gallery> <name> [eta_min]   # attach a task + set waiting_user
    state.py now "<title>" "<detail>" [--open '#/deck/x'] [--who user|agent] [--eta 20]
    state.py busy "<text>" [done] [total]       # live progress bar; `state.py busy off` clears
    state.py eta <key> <min>                    # expected user minutes for a phase (the deck/review strip shows it for the NEXT step)
    state.py count <key> <n>                    # counts.start / counts.now
    state.py metric <key> "<label>" <value>     # upsert a metric tile
    state.py log "<text>"
    state.py pref <key> "<value>"               # remember a kickoff answer (names, region, telegram accounts...) for a resumed session
    state.py show
All commands accept --workspace W (default ~/ContactsCleanup).
"""
import json, os, sys, tempfile
from datetime import datetime
from pathlib import Path

PHASES = [
    ("backup", "Backup", "A full copy before anything changes"),
    ("sources", "Who you talk to", "Telegram, WhatsApp, iMessage — so every card shows when you last talked"),
    ("triage", "Keep or delete", "Go through your contacts, pile by pile"),
    ("polish", "Fix & merge", "Duplicates, names, number formats"),
    ("apply", "Apply", "Changes written to your contacts"),
    ("enrich", "Extras", "People you chat with, Telegram links, photos"),
    ("sync", "Sync apps", "Telegram and WhatsApp pick up the clean list"),
    ("wrapup", "Clean up", "Log out of Telegram, remove temporary files; the backup stays"),
]


def now():
    return datetime.now().isoformat(timespec="seconds")


def load(W):
    p = W / "state.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return None


def save(W, st):
    W.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=W, prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, W / "state.json")


def default_state():
    return {
        "title": "Contacts cleanup",
        "started": datetime.now().strftime("%Y-%m-%d"),
        "counts": {},
        "metrics": [],
        "phases": [{"key": k, "title": t, "status": "todo", "summary": s} for k, t, s in PHASES],
        "now": {"title": "Getting ready", "detail": "Claude is taking a backup of your contacts.", "who": "agent"},
        "log": [],
        "busy": None,
    }


def main(argv):
    W = Path(os.path.expanduser("~/ContactsCleanup"))
    if "--workspace" in argv:
        i = argv.index("--workspace"); W = Path(os.path.expanduser(argv[i + 1])); del argv[i:i + 2]
    def opt(name, default=None):
        if name in argv:
            i = argv.index(name); v = argv[i + 1]; del argv[i:i + 2]; return v
        return default
    if not argv:
        print(__doc__); return
    cmd, args = argv[0], argv[1:]
    st = load(W)
    if cmd == "init":
        if st and "--force" not in args:
            print("state exists (use --force)"); return
        st = default_state()
    elif st is None:
        st = default_state()
    if cmd == "phase":
        key, status = args[0], args[1]
        for ph in st["phases"]:
            if ph["key"] == key:
                ph["status"] = status
                if len(args) > 2: ph["summary"] = args[2]
                break
        else:
            st["phases"].append({"key": key, "title": key.title(), "status": status, "summary": args[2] if len(args) > 2 else ""})
    elif cmd == "task":
        key, kind, name = args[0], args[1], args[2]
        for ph in st["phases"]:
            if ph["key"] == key:
                ph["task"] = {"type": kind, "name": name}
                ph["status"] = "waiting_user"
                if len(args) > 3: ph["eta_min"] = int(args[3])
    elif cmd == "eta":
        for ph in st["phases"]:
            if ph["key"] == args[0]:
                ph["eta_min"] = int(args[1])
                break
        else:
            sys.exit(f"unknown phase {args[0]}")
    elif cmd == "now":
        open_ = opt("--open"); who = opt("--who", "user"); eta = opt("--eta")
        st["now"] = {"title": args[0], "detail": args[1] if len(args) > 1 else "", "who": who}
        if open_: st["now"]["open"] = open_
        if eta: st["now"]["eta_min"] = int(eta)
    elif cmd == "busy":
        if args and args[0] == "off":
            st["busy"] = None
        else:
            st["busy"] = {"text": args[0]}
            if len(args) > 2: st["busy"].update(done=int(args[1]), total=int(args[2]))
    elif cmd == "count":
        st.setdefault("counts", {})[args[0]] = int(args[1])
    elif cmd == "metric":
        key, label, value = args[0], args[1], args[2]
        try: value = int(value)
        except ValueError: pass
        ms = st.setdefault("metrics", [])
        for m in ms:
            if m["key"] == key:
                m.update(label=label, value=value); break
        else:
            ms.append({"key": key, "label": label, "value": value})
    elif cmd == "pref":
        st.setdefault("prefs", {})[args[0]] = args[1] if len(args) > 1 else ""
    elif cmd == "log":
        st.setdefault("log", []).append({"t": now(), "text": args[0]})
        st["log"] = st["log"][-60:]
    elif cmd == "show":
        print(json.dumps(st, ensure_ascii=False, indent=1)); return
    elif cmd != "init":
        sys.exit(f"unknown command {cmd}")
    save(W, st)


if __name__ == "__main__":
    main(sys.argv[1:])
