#!/usr/bin/env python3
"""Analyze a Contacts snapshot -> triage deck + polish review (see reference/contracts.md).

    analyze.py --workspace W [--snapshot FILE] [--region XX] [--english-names] [--only deck|review|both] [--name polish]

Writes:
  decks/icloud-triage.json   piles: duplicates, work imports, nothing-to-reach-them-on, services, junk, everyone else.
                             With sources/signals.json (sources/combine.py) "everyone else" is split by recency: Talked this year (bulk keep),
                             Talked 1-3 years ago, Everyone else (older / one-way), plus No contact anywhere (bulk delete ONLY when every
                             activity app chosen at kickoff, `state.py pref apps ...`, was actually read; otherwise no bulk delete,
                             the hint names the unchecked apps and no card is suggested for delete from signals)
  reviews/polish.json        merges, renames, phones, junk-notes, tg-links, corp-numbers, details
                             (built from the KEPT set: cards the user marked "delete" in decisions/icloud-triage.json are excluded;
                              undecided and "unsure" cards count as kept)

--english-names   also propose English names for Cyrillic cards (opt-in). Fixes that apply to everyone (lookalike letters,
                  full name in the first-name field, "Lastname Firstname") are always proposed.
--identical-names-default on   tick same-name merges (off by default)
--region XX       default country for numbers without '+'. Default: your own contact card, else the most common country code.
--only            run `--only deck` before triage and `--only review` after (the review needs the triage decisions).
Re-running only rewrites the question files, never the answers, but answers are keyed by item id and review name: for a SECOND review
pass use --name polish2 (a re-used name would show the old answers on different items). The deck is safe to rebuild (ids are card ids).
"""
import argparse, collections, re, sys, unicodedata
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "contacts"))
import common as C
import names as N
import phones as P

# ============================================================ heuristics (multilingual)
FREE_MAIL = set("""gmail.com googlemail.com yahoo.com yahoo.co.uk ymail.com outlook.com hotmail.com live.com msn.com icloud.com me.com mac.com
aol.com proton.me protonmail.com gmx.com gmx.de web.de t-online.de mail.ru inbox.ru list.ru bk.ru yandex.ru yandex.com ya.ru rambler.ru
qq.com 163.com 126.com sina.com naver.com daum.net seznam.cz wp.pl o2.pl orange.fr free.fr libero.it tiscali.it hey.com fastmail.com zoho.com
ukr.net i.ua meta.ua tut.by mail.com""".split())

SERVICE_LATIN = set("""taxi cab delivery courier plumber plumbing electrician clinic hospital dentist dental pharmacy restaurant cafe coffee bar pizza pizzeria
sushi burger kebab bakery hotel hostel motel resort school kindergarten nursery university bank support helpdesk hotline helpline repair repairs
locksmith laundry cleaning towing mechanic garage tyre tire gym fitness salon barber barbershop spa nails massage vet veterinary insurance notary shop
store market supermarket airline airport emergency concierge reception security gate parking intercom doorman utilities dispatcher dispatch booking
reservations tickets customs embassy consulate carwash farmacia apotheke pharmacie restaurante ristorante clinica klinik banco banque boulangerie
supermercado peluqueria friseur werkstatt taller serrurier plombier fontanero elektriker klempner plumbers electricians""".split())
SERVICE_PHRASES = ["customer service", "car wash", "call center", "call centre", "post office", "real estate", "front desk", "front gate", "management company", "ski school"]
SERVICE_CYR = ("такси", "таксі", "достав", "курьер", "кур'єр", "сантехн", "электрик", "електрик", "клиник", "клінік", "больниц", "лікарн", "стоматолог", "ресторан",
               "кафе", "пицц", "піц", "суши", "ролл", "гостиниц", "отель", "готел", "хостел", "школ", "детсад", "садик", "банк", "поддержк", "підтримк",
               "сервис", "сервіс", "ремонт", "мастер", "шлагбаум", "домофон", "консьерж", "охран", "парковк", "стоянк", "диспетчер", "аптек", "магазин",
               "салон", "парикмахер", "барбершоп", "маникюр", "массаж", "ветеринар", "страхов", "нотариус", "нотаріус", "почта", "управляющ", "жкх", "тсж",
               "аварийн", "автосервис", "шиномонтаж", "эвакуатор", "грузчик", "грузоперевоз", "клининг", "химчистк", "прачечн", "водоканал", "мфц", "налогов",
               "загс", "справочн", "колл-центр", "горячая линия", "ломбард", "стройматериал", "строймаркет")
SERVICE_CYR_EXACT = {"бар", "банк"}
LEGAL = set("llc ltd inc gmbh ag srl plc corp co ооо зао оао ип пао ао llp sarl bv".split())
RELATION_EN = set("mom dad mum mama papa pops gma gpa grandma grandpa wife husband sis bro sister brother mother father son daughter aunt uncle".split())
JUNK_WORDS = {"unknown", "no name", "noname", "(no name)", "unnamed", "без имени", "неизвестный", "неизвестно", "unknown caller", "?", "n/a", "none", "null", "test"}
RO_RE = re.compile(r"this contact is read-only|read-only contact|только для чтения", re.I)
IDENT_DEFAULT = False
DUP_MAX = 8      # a number/email shared by more than this many cards is a shared line, not a duplicate
MERGE_MAX = 4    # ... and more than this is never offered as a merge edge
DEAD_WORK_LABELS = {"work", "main", "workfax", "pager"}
BULK = {"dupes": [], "work": ["delete", "keep"], "empty": ["delete"], "services": [], "junk": [], "rest": []}
BUCKETS = [
    ("dupes", "Duplicates", "Same number or email as another card. Keep both if unsure - the next step offers to merge them."),
    ("work", "Work imports", "Copied from a company address book (read-only or Outlook/Exchange cards). Usually safe to clear at once - skim for anyone you actually message."),
    ("empty", "Nothing to reach them on", "No phone, no email, no link - just a name."),
    ("services", "Services & businesses", "Taxis, delivery, repairs, clinics, shops... Keep the ones you would really call."),
    ("junk", "Looks like junk", "Single letters, numbers used as names, 'Unknown', emoji-only."),
    ("rest", "Everyone else", "Do you know this person, and would you ever contact them?"),
]


# ============================================================ small helpers
def lbl(label):
    return P.pretty_label(label)


def nz(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def snippet(s, n=160):
    s = nz(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def title_of(c):
    return c["name"] or nz(" ".join(x for x in (c["first"], c["last"]) if x)) or c["org"] or "(no name)"


def initials_of(c):
    words = [w for w in re.split(r"\s+", title_of(c)) if any(ch.isalnum() for ch in w)]
    ini = "".join(next(ch for ch in w if ch.isalnum()) for w in words[:2]).upper()
    return ini or "?"


def classify_url(u):
    """-> (kind, label_text, href). kind: telegram | telegram_id | whatsapp | outlook | link"""
    v = u.strip()
    m = re.search(r"(?:t\.me|telegram\.me|telegram\.dog)/(@?)([A-Za-z0-9_]+)", v, re.I)
    if m:
        if m.group(1) == "@" and re.fullmatch(r"id\d+", m.group(2), re.I):
            return "telegram_id", "Telegram id link", v
        return "telegram", "@" + m.group(2), ("https://" + v) if not re.match(r"[a-z]+://", v, re.I) else v
    m = re.search(r"tg://resolve\?domain=([A-Za-z0-9_]+)", v, re.I)
    if m:
        return "telegram", "@" + m.group(1), "https://t.me/" + m.group(1)
    if v.lower().startswith("tg://user"):
        return "telegram_id", "Telegram id link", v
    m = re.search(r"(?:wa\.me/|whatsapp\.com/send\?phone=)(\+?\d+)", v, re.I)
    if m:
        return "whatsapp", "WhatsApp +" + m.group(1).lstrip("+"), v
    if v.lower().startswith("ms-outlook://"):
        return "outlook", "Outlook link", v
    return "link", v, v if re.match(r"https?://", v, re.I) else ("https://" + v if "." in v and " " not in v else None)


# ============================================================ enrichment
class Card:
    """A contact plus everything derived from it."""
    def __init__(self, c, region, extra):
        self.c = c
        self.id = c["id"]
        self.title = title_of(c)
        self.ph = []       # list of dicts: raw,new,valid,region,e164,key,label,idx,ntype
        for i, x in enumerate(c["phones"]):
            p = P.parse_number(x["value"], region, extra)
            self.ph.append({"raw": x["value"], "new": p.new, "valid": p.valid, "region": p.region, "e164": p.e164.lstrip("+"),
                            "key": P.key10(x["value"]), "label": lbl(x["label"]), "idx": i, "ntype": p.ntype, "reason": p.reason})
        self.emails = [x["value"].strip().lower() for x in c["emails"]]
        self.urls = [(x, classify_url(x["value"])) for x in c["urls"]]
        self.has_contact_url = any(k in ("telegram", "telegram_id", "whatsapp", "link") for _, (k, _t, _h) in self.urls) or bool(c["social"])
        self.readonly = bool(RO_RE.search(c["note"] or ""))
        self.outlook = any(k == "outlook" for _, (k, _t, _h) in self.urls)
        self.pkeys = {p["key"] for p in self.ph if len(p["key"]) >= 7}
        self.ekeys = {e for e in self.emails if "@" in e}
        self.flags = []
        self.suggest = None
        self.reason = None
        self.bucket = None
        self.in_range = None


def is_toll_or_short(card):
    if not card.ph:
        return False
    import phonenumbers as pn
    for p in card.ph:
        d = P.digits(p["raw"])
        if len(d) <= 5:
            continue
        if p["ntype"] in (pn.PhoneNumberType.TOLL_FREE, pn.PhoneNumberType.PREMIUM_RATE, pn.PhoneNumberType.SHARED_COST) or re.match(r"^(8?800|\+?7800)", d):
            continue
        return False
    return True


def service_score(card):
    c = card.c
    name = (c["name"] or "") + " " + nz(" ".join((c["first"], c["last"])))
    tokens = [t for t in re.split(r"[^\w']+", name.lower()) if t]
    score, why = 0, None
    low = name.lower()
    if any(ph in low for ph in SERVICE_PHRASES):
        score += 2; why = "service words in the name"
    else:
        for t in tokens:
            if t in SERVICE_LATIN or t in SERVICE_CYR_EXACT or any(t.startswith(s) for s in SERVICE_CYR if len(s) >= 4):
                score += 2; why = "'%s' in the name" % t; break
    if c["org"] and score == 0:
        lo = c["org"].lower()
        if any(t in SERVICE_LATIN for t in re.split(r"[^\w']+", lo)) or any(lo.startswith(s) for s in SERVICE_CYR if len(s) >= 5):
            score += 1; why = why or "business-like company field"
    if c["company"]:
        score += 2; why = why or "marked as a company card"
    if re.search(r"\b(24/7|24h|24 ?ч)\b", low):
        score += 1
    toks = set(tokens)
    if toks & LEGAL and len(tokens) > 1:
        score += 2; why = why or "company suffix"
    if is_toll_or_short(card):
        score += 2; why = why or "toll-free or short number"
    if c["org"] and c["name"] and c["org"].strip().lower() == c["name"].strip().lower() and not c["first"] and not c["last"]:
        score += 1
    return score, why


def junk_reason(card):
    name = nz(card.c["name"] or " ".join((card.c["first"], card.c["last"])))
    lo = name.lower()
    if not name:
        return "no name at all"
    if lo in JUNK_WORDS or lo.strip("() ") in JUNK_WORDS:
        return "name is '%s'" % name
    if not any(ch.isalnum() for ch in name):
        return "name has no letters (symbols or emoji only)"
    if re.fullmatch(r"[\d\s+()\-.]+", name):
        return "name is just a number"
    if re.fullmatch(r"[A-Za-zА-Яа-я]\.?", name) or re.fullmatch(r"[A-ZА-Я]{2}\.?", name):
        return "name is just initials"
    return None


# ============================================================ groups (shared phone / email / name)
class UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]; x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def names_compatible(a, b):
    """Could these two cards plausibly be the same person? (used to judge shared-number groups)"""
    if not a.c["name"].strip() or not b.c["name"].strip():
        return True
    score, _ = N.same_person(a.c, b.c)
    if score >= 0.8:
        return True
    ta, tb = N.core_tokens(a.title), N.core_tokens(b.title)
    if not ta or not tb:
        return True
    ca, cb = {N.canon(t) for t in ta}, {N.canon(t) for t in tb}
    if len(ta) == 1 or len(tb) == 1:           # "Anna" vs "Anna Petrova"
        return bool(ca & cb) or score >= 0.55
    return False


def richness(card):
    c = card.c
    return (len(c["phones"]) + len(c["emails"]) + 0.5 * len(c["urls"]) + bool(c["org"]) + bool(c["note"]) + bool(c["job"])
            + (1 if c["first"] and c["last"] else 0) + (2 if c.get("hasImage") else 0))


def pick_survivor(members):
    return max(members, key=lambda m: (m.c["isMe"], richness(m), -ord_created(m)))


def ord_created(m):
    s = (m.c.get("created") or "")
    return -int(re.sub(r"\D", "", s)[:14] or 0)  # older (smaller timestamp) => larger value => preferred


def shared_index(cards):
    byp, bye = collections.defaultdict(list), collections.defaultdict(list)
    for i, cd in enumerate(cards):
        for k in cd.pkeys:
            byp[k].append(i)
        for k in cd.ekeys:
            bye[k].append(i)
    return byp, bye


def build_groups(cards, with_names=True):
    """Union-find over shared phones/emails (+ same-person names). Returns [(members, edges)] where edges are
    (kind, a, b, text) tuples; kind in phone|email|name|name-conflict."""
    n = len(cards)
    uf = UF(n)
    edges = []
    byp, bye = shared_index(cards)
    for kind, index in (("phone", byp), ("email", bye)):
        for key, idxs in index.items():
            if 1 < len(idxs) <= MERGE_MAX:
                for j in idxs[1:]:
                    a, b = idxs[0], j
                    ok = names_compatible(cards[a], cards[b])
                    shown = next((p["new"] for p in cards[a].ph if p["key"] == key), key) if kind == "phone" else key
                    edges.append((kind if ok else kind + "-conflict", a, b, "%s %s" % ("Same number" if kind == "phone" else "Same email", shown)))
                    uf.union(a, b)
    if with_names:
        sur = collections.defaultdict(set)
        singles = collections.defaultdict(list)
        for i, cd in enumerate(cards):
            if getattr(cd, "bucket", None) in ("services", "junk"):
                continue          # names like "Gate Parking" / "Taxi X" are not people: never name-match them
            toks = N.core_tokens(cd.title)
            if len(toks) >= 2:
                for t in (toks[0], toks[-1]):
                    sur[N.surname_stem(N.canon(t))[:4]].add(i)
                    sur[N.surname_stem(t)[:4]].add(i)
            elif len(toks) == 1:
                singles[N.canon(toks[0])].append(i)
        seen = set()

        def test(a, b):
            if a == b or (min(a, b), max(a, b)) in seen:
                return
            seen.add((min(a, b), max(a, b)))
            sc, why = N.same_person(cards[a].c, cards[b].c)
            if sc >= 0.8:
                edges.append(("name", a, b, why)); uf.union(a, b)

        for members in sur.values():
            if 2 <= len(members) <= 60:
                m = sorted(members)
                for x in range(len(m)):
                    for y in range(x + 1, len(m)):
                        test(m[x], m[y])
        for i, cd in enumerate(cards):
            if cd.c["nick"] and getattr(cd, "bucket", None) not in ("services", "junk"):
                for t in N.norm_tokens(cd.c["nick"])[:1]:
                    for j in singles.get(N.canon(t), []):
                        test(i, j)
    comp = collections.defaultdict(list)
    for i in range(n):
        comp[uf.find(i)].append(i)
    out = []
    for root, members in comp.items():
        if len(members) > 1:
            es = [e for e in edges if uf.find(e[1]) == root]
            out.append((members, es))
    return out


# ============================================================ deck
def card_fields(cd, cluster_note=None):
    c = cd.c
    f = []
    for p in cd.ph[:4]:
        sub = " ".join(x for x in (P.flag(p["region"]) if p["valid"] else "", p["label"]) if x)
        f.append({"icon": "phone", "text": p["new"] if p["valid"] else p["raw"], "sub": sub})
    if len(cd.ph) > 4:
        f.append({"icon": "phone", "text": "+%d more numbers" % (len(cd.ph) - 4)})
    for x in c["emails"][:3]:
        f.append({"icon": "email", "text": x["value"], "sub": lbl(x["label"])})
    shown = 0
    for x, (kind, text, href) in cd.urls:
        if kind == "outlook" or shown >= 3:
            continue
        icon = {"telegram": "telegram", "telegram_id": "telegram", "whatsapp": "whatsapp"}.get(kind, "link")
        item = {"icon": icon, "text": text}
        if href:
            item["href"] = href
        f.append(item); shown += 1
    note = c["note"] or ""
    if note.strip() and not cd.readonly:
        f.append({"icon": "note", "text": snippet(note)})
    if c["birthday"]:
        f.append({"icon": "birthday", "text": str(c["birthday"])[:10]})
    if c["addresses"]:
        f.append({"icon": "location", "text": "%d address%s" % (c["addresses"], "" if c["addresses"] == 1 else "es")})
    return f


def build_deck(cards, region, snap_name):
    byp, bye = shared_index(cards)
    ranges = P.corporate_ranges([(cd.id, p["e164"], p["new"]) for cd in cards for p in cd.ph if p["valid"] and p["e164"]])
    range_of = {}
    for pre, r in ranges.items():
        for cid in r["ids"]:
            range_of.setdefault(cid, r["pattern"])
    # directory-like domains: a corporate email domain on >= 12 cards
    dom_cards = collections.defaultdict(set)
    for cd in cards:
        for e in cd.emails:
            d = e.split("@")[-1]
            if "@" in e and d not in FREE_MAIL:
                dom_cards[d].add(cd.id)
    dir_domains = {d for d, s in dom_cards.items() if len(s) >= 12}
    groups = build_groups(cards, with_names=False)
    gid = {}
    for k, (members, _e) in enumerate(groups):
        for m in members:
            gid[m] = k
    for i, cd in enumerate(cards):
        c = cd.c
        # shared-number flags
        shared_names = []
        for key in cd.pkeys:
            idx = [j for j in byp[key] if j != i]
            if 0 < len(idx) <= DUP_MAX:
                shared_names += [("number", cards[j].title) for j in idx]
            elif len(idx) > DUP_MAX:
                cd.flags.append({"tone": "info", "text": "Number %s is on %d cards (shared line?)" % (next(p["new"] for p in cd.ph if p["key"] == key), len(idx) + 1)})
        for key in cd.ekeys:
            idx = [j for j in bye[key] if j != i]
            if 0 < len(idx) <= DUP_MAX:
                shared_names += [("email", cards[j].title) for j in idx]
        cd.dup_with = list(dict.fromkeys(shared_names))
        if cd.dup_with:
            kinds = {k for k, _ in cd.dup_with}
            who = list(dict.fromkeys(n for _, n in cd.dup_with))
            cd.flags.append({"tone": "warn", "text": "Same %s as %s%s" % (" / ".join(sorted(kinds)), ", ".join(who[:3]), " +%d more" % (len(who) - 3) if len(who) > 3 else "")})
        if cd.id in range_of:
            cd.in_range = range_of.get(cd.id)
            cd.flags.append({"tone": "warn", "text": "Company number range %s - may be dead or reassigned" % cd.in_range})
        if cd.readonly:
            cd.flags.append({"tone": "info", "text": "Read-only copy from a work directory"})
        for p in cd.ph:
            if not p["valid"] and p["reason"] in ("not a valid number",) and not (len(P.digits(p["raw"])) <= 5):
                cd.flags.append({"tone": "info", "text": "Number %s looks incomplete" % p["raw"]}); break
        # directory-like?
        cd.directory = None
        if not cd.readonly and not cd.outlook:
            doms = [e.split("@")[-1] for e in cd.emails if "@" in e and e.split("@")[-1] in dir_domains]
            if doms:
                labels = {p["label"] for p in cd.ph if p["label"]}
                personal = labels & {"mobile", "home", "iphone"}
                if not personal:
                    cd.directory = doms[0]
    # bucket assignment (precedence: work > empty > dupes > services > junk > rest)
    for cd in cards:
        c = cd.c
        if cd.readonly or cd.outlook or cd.directory:
            cd.bucket = "work"
            cd.reason = "Imported from a company directory" if cd.readonly or cd.outlook else "Company-directory style card (%s)" % cd.directory
            if cd.readonly or cd.outlook:
                cd.suggest = "delete"
            else:
                cd.flags.append({"tone": "info", "text": "Only a work number/email at %s" % cd.directory})
            continue
        if not c["phones"] and not c["emails"] and not cd.has_contact_url:
            cd.bucket = "empty"
            if len(nz(c["note"])) < 30 and not c["birthday"] and not c["addresses"]:
                cd.suggest = "delete"; cd.reason = "No phone, email or link"
            else:
                cd.reason = "Nothing to reach them on, but it has a note/address - worth a look"
            continue
        if cd.dup_with:
            cd.bucket = "dupes"
            continue
        sc, why = service_score(cd)
        if sc >= 2:
            cd.bucket = "services"; cd.reason = why
            continue
        jr = junk_reason(cd)
        if jr:
            cd.bucket = "junk"; cd.reason = jr
            cd.flags.append({"tone": "warn", "text": jr[0].upper() + jr[1:]})
            if not c["phones"] and not c["emails"]:
                cd.suggest = "delete"
            continue
        cd.bucket = "rest"
        if cd.in_range and len(c["phones"]) == 1 and not c["emails"]:
            cd.suggest = "unsure"; cd.reason = "Only number is in a company range - it may be dead"
    # duplicate suggestions: an exact subset copy of a name-compatible survivor can go
    for members, _e in groups:
        mem = [cards[m] for m in members if cards[m].bucket == "dupes"]
        if len(mem) < 2:
            continue
        surv = pick_survivor(mem)
        for m in mem:
            if m is surv:
                continue
            if (m.pkeys <= surv.pkeys and m.ekeys <= surv.ekeys and names_compatible(m, surv)
                    and (not nz(m.c["note"]) or nz(m.c["note"]) in nz(surv.c["note"]))
                    and (not m.c["org"] or m.c["org"] == surv.c["org"])):
                m.suggest = "delete"; m.reason = "Everything on this card is already on '%s'" % surv.title
        gname = min(m.title.lower() for m in mem)
        for m in mem:
            m.sortkey = (0, gname, m.title.lower())
    # assemble (your own "me" card is never offered for deletion)
    out_cards = []
    for cd in cards:
        c = cd.c
        if c["isMe"]:
            continue
        sub = " · ".join(x for x in (c["org"] if c["org"] != cd.title else "", c["job"]) if x)
        item = {"id": cd.id, "bucket": cd.bucket, "title": cd.title, "subtitle": sub, "initials": initials_of(c),
                "fields": card_fields(cd), "flags": cd.flags}
        if cd.suggest:
            item["suggest"] = cd.suggest
        if cd.reason:
            item["reason"] = cd.reason
        out_cards.append((getattr(cd, "sortkey", (1, cd.title.lower(), "")), item))
    order = {k: i for i, (k, _l, _h) in enumerate(BUCKETS)}
    out_cards.sort(key=lambda t: (order[t[1]["bucket"]], t[0]))
    counts = collections.Counter(it["bucket"] for _, it in out_cards)
    deck = {
        "name": "icloud-triage", "title": "Keep or delete?",
        "subtitle": "Go pile by pile. Cards you skip stay exactly as they are.",
        "actions": [{"key": "keep", "label": "Keep", "hotkey": "k", "tone": "positive", "swipe": "right"},
                    {"key": "delete", "label": "Delete", "hotkey": "d", "tone": "negative", "swipe": "left"},
                    {"key": "unsure", "label": "Not sure", "hotkey": "u", "tone": "neutral", "swipe": "up"}],
        "buckets": [{"key": k, "label": l, "hint": h, "bulk": BULK[k]} for k, l, h in BUCKETS if counts[k]],
        "cards": [it for _, it in out_cards],
        "submit_note": "Nothing is deleted yet. Next you get one list of every change to approve, and a backup already exists.",
        "sent_note": "Nothing has been deleted - you approve the final list in the next step.",
        "snapshot": snap_name, "region": region,
    }
    return deck, counts, ranges


# ============================================================ review
def card_lines(cd):
    lines = [("%s %s" % (P.flag(p["region"]), p["new"]) if p["valid"] and p["region"] else p["raw"]).strip() for p in cd.ph[:4]]
    lines += [x["value"] for x in cd.c["emails"][:2]]
    if cd.c["org"]:
        lines.append(cd.c["org"])
    return lines


def build_review(cards, region, english, snap_name, ranges, bucket_of, name="polish"):
    sections = []
    byid = {c.id: c for c in cards}
    for cd in cards:
        cd.bucket = bucket_of.get(cd.id, getattr(cd, "bucket", None))
    # ---- merges
    groups = build_groups(cards, with_names=True)
    items = []
    for members, edges in groups:
        mem = [cards[m] for m in members]
        surv = pick_survivor(mem)
        kinds = {e[0] for e in edges}
        uf2 = UF(len(cards))        # members joined by a shared number/email whose names are compatible; name edges are extra evidence only
        for e in edges:
            if e[0] in ("phone", "email"):
                uf2.union(e[1], e[2])
        strong = len({uf2.find(m) for m in members}) == 1
        reasons = []
        for e in edges:
            t = e[3]
            if e[0].endswith("-conflict"):
                t = "%s, but the names differ (family or a shared line?)" % t
            if t not in reasons:
                reasons.append(t)
        default = strong and len(mem) <= 6
        if not default and IDENT_DEFAULT and kinds <= {"name"} and all(e[3] == "Same name" for e in edges) and len(mem) <= 4:
            default = True
        items.append({"default": default, "why": "; ".join(reasons[:3]), "survivor": surv.id,
                      "cards": [{"id": m.id, "title": m.title, "lines": card_lines(m)} for m in sorted(mem, key=lambda m: (m is not surv, m.title.lower()))]})
    items.sort(key=lambda it: (not it["default"], it["cards"][0]["title"].lower()))
    for k, it in enumerate(items):
        it["id"] = "m%d" % (k + 1)
    if items:
        sections.append({"key": "merges", "type": "merge", "title": "Merge duplicates",
                         "hint": "Phones, emails, links and notes are combined into the highlighted card; the others are removed. Ticked = same number or email. "
                                 "Unticked are my guesses from similar names - tick them if they're the same person. Click a card to choose which one stays.",
                         "items": items})
    merged_cards = {c["id"] for it in items for c in it["cards"]}
    # ---- renames / name fixes
    ren = []
    for cd in cards:
        c = cd.c
        prop = None
        if english and N.has_cyrillic(" ".join((c["name"], c["first"], c["last"]))):
            prop = N.english_proposal(c)
            if prop:
                prop = dict(prop)
        if prop is None:
            fx = N.latin_fixes(c)
            if fx and cd.bucket == "services" and "lookalike" not in fx["why"]:
                fx = None
            if fx:
                prop = {"first": fx["first"], "last": fx["last"], "org": c["org"], "why": fx["why"]}
        if prop:
            ren.append({"id": cd.id, "default": True, "label": cd.title, "sub": c["org"] or "", "why": prop["why"],
                        "values": {"first": prop["first"], "last": prop["last"], "org": prop["org"]}})
    ren.sort(key=lambda it: it["label"].lower())
    if ren:
        sections.append({"key": "renames", "type": "edit", "title": "Rename to English" if english else "Fix names",
                         "hint": ("Edit any field. 'Company / note' is what shows under the name on your phone. Untick to leave a card as it is."),
                         "columns": [{"key": "first", "label": "First"}, {"key": "last", "label": "Last"}, {"key": "org", "label": "Company / note"}],
                         "items": ren})
    # ---- phones
    ph_items = []
    for cd in cards:
        seen = {}
        for p in cd.ph:
            if not p["valid"] and not p["raw"].strip():
                continue
            target = p["new"] if p["valid"] else p["raw"]
            k = P.key10(target)
            dup = bool(k) and k in seen
            if dup:
                ph_items.append({"id": "%s|%d" % (cd.id, p["idx"]), "default": True, "label": cd.title, "before": p["raw"],
                                 "after": "(duplicate of %s - removed)" % seen[k], "dup": True})
            else:
                if k:
                    seen[k] = target
                if p["valid"] and p["new"] != p["raw"]:
                    ph_items.append({"id": "%s|%d" % (cd.id, p["idx"]), "default": True, "label": cd.title, "before": p["raw"], "after": p["new"]})
    ph_items.sort(key=lambda it: (it["label"].lower(), it["id"]))
    if ph_items:
        sections.append({"key": "phones", "type": "toggle", "title": "Fix number formats", "collapsed": True, "bulk_toggle": True,
                         "hint": "Every number becomes international format (+country code) so it works from any country and WhatsApp/Telegram can match it. Labels stay.",
                         "items": ph_items})
    # ---- junk notes / outlook links
    jn = []
    for cd in cards:
        note = cd.c["note"] or ""
        if note.strip():
            paras = [p for p in re.split(r"\n+", note) if p.strip()]
            kept = [p for p in paras if not RO_RE.search(p)]
            new = "\n".join(kept).strip()
            if RO_RE.search(note) and new != note.strip():
                jn.append({"id": cd.id + "|note", "default": True, "label": cd.title, "before": snippet(note, 90), "after": snippet(new, 90) if new else "(note removed)", "value": new})
            elif nz(note).lower() == nz(cd.c["name"]).lower() and note.strip():
                jn.append({"id": cd.id + "|note", "default": True, "label": cd.title, "before": snippet(note, 90), "after": "(note removed)", "value": ""})
        for x, (kind, _t, _h) in cd.urls:
            if kind == "outlook":
                jn.append({"id": "%s|url|%s" % (cd.id, x["value"]), "default": True, "label": cd.title, "before": x["value"], "after": "(link removed)", "kind": "url"})
    jn.sort(key=lambda it: it["label"].lower())
    if jn:
        sections.append({"key": "junk-notes", "type": "toggle", "title": "Remove junk notes", "collapsed": True, "bulk_toggle": True,
                         "hint": "Company-directory boilerplate ('This contact is read-only...'), notes that just repeat the name, and Outlook links.", "items": jn})
    # ---- redundant telegram @id links
    tg = []
    for cd in cards:
        real = any(k == "telegram" for _, (k, _t, _h) in cd.urls)
        if real:
            for x, (kind, _t, _h) in cd.urls:
                if kind == "telegram_id":
                    tg.append({"id": "%s|tg|%s" % (cd.id, x["value"]), "default": True, "label": cd.title, "before": x["value"], "after": "(link removed)"})
    tg.sort(key=lambda it: it["label"].lower())
    if tg:
        sections.append({"key": "tg-links", "type": "toggle", "title": "Redundant Telegram links", "collapsed": True, "bulk_toggle": True,
                         "hint": "The Telegram app writes t.me/@id... links into cards. These cards already have a real t.me/<username> link, so the @id one is noise.", "items": tg})
    # ---- company number ranges
    cr = []
    for pre, r in ranges.items():
        for cid in r["ids"]:
            cd = byid.get(cid)
            if not cd:
                continue
            only = len(cd.c["phones"]) == 1 and not cd.c["emails"]
            for p in cd.ph:
                if p["e164"].startswith(pre):
                    cr.append({"id": "%s|%d" % (cd.id, p["idx"]), "default": False, "label": cd.title + (" - ONLY contact detail" if only else ""),
                               "before": p["new"] if p["valid"] else p["raw"], "after": "(remove number)", "why": "Company range " + r["pattern"]})
    cr.sort(key=lambda it: it["label"].lower())
    if cr:
        sections.append({"key": "corp-numbers", "type": "toggle", "title": "Company phone numbers that may be dead", "collapsed": True, "bulk_toggle": True,
                         "hint": "These numbers sit in a block of company SIMs (many cards share the same prefix). If the employer changed or the person left, they are probably dead "
                                 "or reassigned. Tick to remove the number from the card.", "items": cr})
    # ---- details (first-name-only / nothing to reach)
    det = []
    for cd in cards:
        c = cd.c
        toks = [t for t in re.split(r"\s+", cd.title) if t]
        nothing = not c["phones"] and not c["emails"] and not cd.has_contact_url
        single = len(toks) == 1 and not c["org"] and cd.title.lower() not in RELATION_EN and cd.title.lower() not in {w.lower() for w in N.RELATION}
        if bucket_of.get(cd.id) in ("services",):
            continue
        if nothing or single:
            info = ", ".join([p["new"] if p["valid"] else p["raw"] for p in cd.ph[:2]] + [e["value"] for e in c["emails"][:1]])
            if not info:
                tgs = [t for _x, (k, t, _h) in cd.urls if k == "telegram"]
                info = ("Telegram " + tgs[0]) if tgs else ("link only" if cd.has_contact_url else "no phone or email")
            det.append({"id": cd.id, "label": cd.title, "sub": info, "why": "No phone or email" if nothing else "First name only",
                        "values": {}, "allow_delete": True})
    det.sort(key=lambda it: it["label"].lower())
    if det:
        sections.append({"key": "details", "type": "form", "title": "Fill in the gaps",
                         "hint": "Add a surname, a number, or a note on who this is. Leave a row blank to skip it, or tick Delete.",
                         "columns": [{"key": "first", "label": "First"}, {"key": "last", "label": "Last"}, {"key": "phone", "label": "Phone"}, {"key": "note", "label": "Who is this?"}],
                         "items": det})
    return {"name": name, "title": "Review the changes",
            "subtitle": "Untick anything you disagree with. Nothing changes until you press Apply.",
            "submit_label": "Apply these changes", "sections": sections, "snapshot": snap_name, "region": region, "english_names": english}


SIGNAL_NICE = {"telegram": "Telegram", "whatsapp": "WhatsApp", "imessage": "iMessage", "calls": "your call history", "linkedin": "LinkedIn"}
# what a missing app means for the "No contact anywhere" hint: "<App> wasn't checked, so some of these may be <friends>"
SIGNAL_FRIENDS = {"telegram": "Telegram friends", "whatsapp": "WhatsApp friends", "imessage": "people you text", "calls": "people you phone"}
ACTIVITY_APPS = ("telegram", "whatsapp", "imessage", "calls")   # apps whose chats/calls say "I talk to this person" (LinkedIn is enrichment only)
THIS_YEAR_DAYS, MID_DAYS = 365, 3 * 365


def chosen_apps(W):
    """The activity apps the user picked at kickoff (`state.py pref apps telegram,whatsapp,...`), normalised to ACTIVITY_APPS keys.
    [] when the pref is missing or 'none' (then nothing can be called 'unchecked')."""
    raw = str((C.state_get(W).get("prefs") or {}).get("apps") or "").lower()
    out = []
    for tok in re.split(r"[,;|]+", raw):
        t = tok.strip()
        key = ("telegram" if "telegram" in t or t == "tg" else "whatsapp" if "whatsapp" in t else
               "imessage" if ("imessage" in t or "sms" in t or t in ("messages", "texts", "text")) else
               "calls" if "call" in t else None)
        if key and key not in out:
            out.append(key)
    return out


def unchecked_apps(W, sig):
    """Chosen activity apps that have NO activity data in signals.json coverage (never read, failed, or read but empty).
    Also flags a Telegram that was read for fewer accounts than the user said they have. -> list of (app key, human label)."""
    cov = sig.get("coverage") or {}
    miss = [(a, SIGNAL_NICE[a]) for a in chosen_apps(W) if (cov.get(a) or {}).get("role") != "activity"]
    if not any(a == "telegram" for a, _ in miss) and "telegram" in chosen_apps(W):
        m = re.match(r"\s*(\d+)", str((C.state_get(W).get("prefs") or {}).get("telegram_accounts") or ""))
        loaded = ((C.read_json(W / "sources" / "telegram" / "people.json", {}) or {}).get("meta") or {}).get("accounts") or []
        if m and int(m.group(1)) > 1 and loaded and len(loaded) < int(m.group(1)):
            miss.append(("telegram", "one of your Telegram accounts"))
    return miss


def _join(items, word="and"):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " " + word + " " + items[-1]


def apply_signals(deck, W):
    """Merge W/sources/signals.json (from sources/combine.py) into the triage deck:
      - a 'Last talked' line on every card and soft suggestions;
      - 'Everyone else' split by recency into 'Talked this year' (bulk: keep), 'Talked 1-3 years ago' (one by one) and what is left
        ('Everyone else': older, or only ever one-way);
      - a 'No contact anywhere' pile carved out of 'Everyone else'.
    Partial-signal safety: if an app the user chose (state prefs.apps) has no activity data in the signals coverage, that pile gets NO bulk
    delete, its hint names the unchecked apps, and signals never suggest 'delete'. Piles are ordered fastest win first: the bulk-clearable
    ones, then the one-by-one piles. No-op when there is no signals file. Returns the number of cards moved to 'No contact anywhere'."""
    sig = C.read_json(W / "sources" / "signals.json", None)
    if not sig or not sig.get("cards"):
        return 0
    per = sig["cards"]; moved = 0
    NICE = SIGNAL_NICE
    srcs = ", ".join(NICE.get(k, k) for k, v in (sig.get("coverage") or {}).items() if (v or {}).get("role") != "enrichment") or "your chat apps"
    missing = unchecked_apps(W, sig)
    deck["signals_unchecked"] = [lab for _a, lab in missing]      # additive, ignored by the UI: why bulk delete is off
    try:
        today = date.fromisoformat(str(sig.get("today"))[:10])
    except ValueError:
        today = date.today()
    ty, t3 = [], []
    for it in deck["cards"]:
        s = per.get(it["id"])
        if not s:
            continue
        if s.get("deck_field"):
            it["fields"].append(s["deck_field"])
        sug = s.get("suggest")
        if sug == "delete" and missing:
            sug = None      # an app we could not read may hold this person: never hint at deleting on partial evidence
        if not it.get("suggest") and sug:
            it["suggest"] = sug; it["reason"] = s.get("reason") or ("No chats or calls found in " + srcs)
        if s.get("signal") == "recent" and not it.get("suggest"):
            it["suggest"] = "keep"; it["reason"] = "You talked " + (s.get("human") or "recently")
        if it["bucket"] != "rest":
            continue
        if s.get("signal") == "none":
            it["bucket"] = "nocontact"; moved += 1
            continue
        tw = s.get("last_contact_two_way")      # one-way inbound (spam, OTP) never counts as "talked"
        try:
            days = (today - date.fromisoformat(tw)).days if tw else None
        except ValueError:
            days = None
        if days is not None and days <= THIS_YEAR_DAYS:
            it["bucket"] = "talked_year"; ty.append((days, it))
            if not it.get("suggest"):
                it["suggest"] = "keep"; it["reason"] = "You talked " + (s.get("human") or "this year")
        elif days is not None and days <= MID_DAYS:
            it["bucket"] = "talked_mid"; t3.append((days, it))
    if not (moved or ty or t3):
        return 0
    for _d, it in sorted(ty, key=lambda x: x[0]) + sorted(t3, key=lambda x: x[0]):
        it["_days"] = _d
    new = {}
    if ty:
        new["talked_year"] = {"key": "talked_year", "label": "Talked this year",
            "hint": "You chatted or called in the last 12 months. Safe to keep them all in one click; skim first if you want to.", "bulk": ["keep"]}
    if t3:
        new["talked_mid"] = {"key": "talked_mid", "label": "Talked 1\u20133 years ago",
            "hint": "Older conversations. Keep the ones you would still message, delete the rest.", "bulk": []}
    if moved:
        if missing:
            names = _join([m[1] for m in missing])
            friends = _join([SIGNAL_FRIENDS.get(a, "friends") for a, _ in missing], "or")
            verb = "wasn't" if len(missing) == 1 else "weren't"
            hint = ("No chats, texts or calls found in %s. %s %s checked, so some of these may be %s. "
                    "Go through them one by one; there is no bulk delete for this pile." % (srcs, names[0].upper() + names[1:], verb, friends))
            new["nocontact"] = {"key": "nocontact", "label": "No contact anywhere", "hint": hint, "bulk": []}
        else:
            new["nocontact"] = {"key": "nocontact", "label": "No contact anywhere",
                "hint": "No chats, texts or calls found in " + srcs + ". Skim for the dentist or landlord you'd still call, keep those, then clear the rest in one click.",
                "bulk": ["delete"]}
    if ty or t3:
        for b in deck["buckets"]:
            if b["key"] == "rest":
                b["hint"] = "Last talked more than 3 years ago, or they only ever wrote to you. Would you ever contact them?"
    # fastest win first: the bulk-clearable piles (existing ones keep their place), then the one-by-one piles
    slow_keys = ("services", "junk", "talked_mid", "rest")
    head = [b for b in deck["buckets"] if b["key"] not in slow_keys]
    slow = [b for b in deck["buckets"] if b["key"] in slow_keys]
    fast_new = [new[k] for k in ("talked_year", "nocontact") if k in new and new[k]["bulk"]]
    slow_new = [new[k] for k in ("nocontact",) if k in new and not new[k]["bulk"]]
    slow_by = dict((b["key"], b) for b in slow)
    slow_by.update((k, new[k]) for k in ("talked_mid",) if k in new)
    one_by_one = [slow_by[k] for k in ("services", "junk") if k in slow_by]
    tail = [slow_by[k] for k in ("talked_mid", "rest") if k in slow_by]
    deck["buckets"] = head + fast_new + one_by_one + slow_new + tail
    order = {b["key"]: i for i, b in enumerate(deck["buckets"])}
    deck["cards"].sort(key=lambda c: (order.get(c["bucket"], 99), c.get("_days", 0) if c["bucket"] in ("talked_year", "talked_mid") else 0))
    for c in deck["cards"]:
        c.pop("_days", None)
    if not any(c["bucket"] == "rest" for c in deck["cards"]):
        deck["buckets"] = [b for b in deck["buckets"] if b["key"] != "rest"]
    return moved


# ============================================================ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    C.add_ws_arg(ap)
    ap.add_argument("--snapshot"); ap.add_argument("--region"); ap.add_argument("--english-names", action="store_true")
    ap.add_argument("--only", choices=["deck", "review", "both"], default="both")
    ap.add_argument("--name", default="polish", help="name of the review file to write (default polish). Use a NEW name (polish2) for a second pass: "
                    "answers are saved per review name, so reusing 'polish' would show the old answers on different items")
    ap.add_argument("--identical-names-default", choices=["on", "off"], default="off",
                    help="tick merges where two cards have the exact same name (different numbers) by default (default: off - same-name merges are only guesses)")
    a = ap.parse_args()
    global IDENT_DEFAULT
    IDENT_DEFAULT = a.identical_names_default == "on"
    W = C.ws_path(a.workspace)
    snap = Path(a.snapshot).expanduser() if a.snapshot else C.latest_snapshot(W)
    if not snap or not snap.exists():
        C.die("No snapshot found. Run contacts/export.py (or backup.py) first, or pass --snapshot FILE.")
    contacts = C.load_snapshot(snap)
    if not contacts:
        C.die("The snapshot is empty.")
    region, how = P.infer_region(contacts, a.region)
    regions = collections.Counter()
    for c in contacts:
        for x in c["phones"]:
            if x["value"].strip().startswith(("+", "00")):
                p = P.parse_number(x["value"], region)
                if p.valid and p.region:
                    regions[p.region] += 1
    extra = [r for r, _ in regions.most_common(5)]
    cards = [Card(c, region, extra) for c in contacts]
    snap_ref = str(snap.relative_to(W)) if str(snap).startswith(str(W)) else str(snap)
    print("Analyzing %d contacts from %s" % (len(cards), snap.name))
    print("Default region for numbers without '+': %s (%s)" % (region, how))
    C.state(W, "busy", "Analyzing your contacts")
    deck, counts, ranges = build_deck(cards, region, snap_ref)
    moved = apply_signals(deck, W)
    if moved or any(it["bucket"] in ("talked_year", "talked_mid") for it in deck["cards"]):
        counts = collections.Counter(it["bucket"] for it in deck["cards"])
        print("Signals (sources/signals.json): %d cards in 'No contact anywhere', %d talked this year, %d talked 1-3 years ago" % (
            moved, counts["talked_year"], counts["talked_mid"]))
    if deck.get("signals_unchecked"):
        print("WARNING: not checked: %s (chosen at kickoff, but not fully read into sources/signals.json). 'No contact anywhere' therefore has NO bulk "
              "delete and signals never suggest delete. Read it, then re-run combine.py + analyze.py --only deck to unlock the bulk delete."
              % ", ".join(deck["signals_unchecked"]))
    bucket_of = {cd.id: cd.bucket for cd in cards}
    if a.only in ("deck", "both"):
        C.write_json(W / "decks" / "icloud-triage.json", deck)
        print("\nDeck -> decks/icloud-triage.json")
        for k, l in [(b["key"], b["label"]) for b in deck["buckets"]]:
            if counts[k]:
                sug = sum(1 for it in deck["cards"] if it["bucket"] == k and it.get("suggest") == "delete")
                print("  %-26s %4d%s" % (l, counts[k], ("   (%d suggested for delete)" % sug) if sug else ""))
        if ranges:
            print("  company number ranges found: %s" % ", ".join("%s (%d numbers)" % (r["pattern"], len(r["numbers"])) for r in ranges.values()))
    if a.only in ("review", "both"):
        dec = C.read_json(W / "decisions" / "icloud-triage.json", {}) or {}
        deleted = {k for k, v in (dec.get("decisions") or {}).items() if v == "delete"}
        kept = [cd for cd in cards if cd.id not in deleted]
        have = "decisions/icloud-triage.json" if dec else "no triage decisions yet - everything counts as kept"
        print("\nReview built from %d kept cards (%d marked delete; %s)" % (len(kept), len(deleted), have))
        review = build_review(kept, region, a.english_names, snap_ref, ranges, bucket_of, a.name)
        if (W / "decisions" / (a.name + ".json")).exists():
            print("WARNING: decisions/%s.json already exists. Its answers belong to the PREVIOUS %s review (ids like m1 now mean different items, "
                  "and it is marked submitted). Re-run with --name <new name> (e.g. polish2) unless you mean to redo the same review." % (a.name, a.name))
        C.write_json(W / "reviews" / (a.name + ".json"), review)
        print("Review -> reviews/%s.json" % a.name)
        for s in review["sections"]:
            extra_s = ""
            if s["key"] == "merges":
                on = sum(1 for i in s["items"] if i["default"])
                extra_s = "   (%d ticked by default: same number/email; %d name-only guesses)" % (on, len(s["items"]) - on)
            print("  %-14s %4d%s" % (s["key"], len(s["items"]), extra_s))
        if not review["sections"]:
            print("  nothing to fix - your contacts are already tidy")
    C.state(W, "busy", "off")
    C.state(W, "log", "Analyzed %d contacts" % len(cards))


if __name__ == "__main__":
    main()
