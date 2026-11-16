"""Name toolkit shared by the Contacts / Telegram / WhatsApp steps (stdlib only).

    translit(s)                    Cyrillic -> Latin (case preserved), BGN-ish: Смелый -> Smely, Соколова -> Sokolova
    fix_homoglyphs(s)              Cyrillic letters hiding inside Latin words (and vice versa) -> (fixed, changed)
    norm_tokens(s) / canon(t)      comparison tokens: homoglyph-fixed, transliterated, lowercased, nickname-canonicalised
    same_person(a, b)              (score 0..1, why) for two names (str or dict with name/first/last/nick)
    english_proposal(card)         propose English first/last/org for a Cyrillic card (relationship words -> org, surname-first flip)
    latin_fixes(card)              fixes that apply to everyone: homoglyphs, full name in first field, "Lastname Firstname"
    script_of(s), has_cyrillic(s), has_non_latin(s)

`a`/`b`/`card` may be a plain string or a dict with any of: name, first, last, nick, org.
"""
import difflib
import re
import unicodedata
from functools import lru_cache

# ------------------------------------------------------------------ scripts
@lru_cache(maxsize=4096)
def _script_of_char(ch):
    if not ch.isalpha():
        return None
    try:
        n = unicodedata.name(ch)
    except ValueError:
        return "other"
    for k in ("LATIN", "CYRILLIC", "GREEK", "ARABIC", "HEBREW", "THAI", "HANGUL", "HIRAGANA", "KATAKANA", "DEVANAGARI", "ARMENIAN", "GEORGIAN"):
        if n.startswith(k):
            return k.lower()
    if n.startswith("CJK"):
        return "cjk"
    return "other"


def scripts_in(s):
    return {x for x in (_script_of_char(c) for c in (s or "")) if x}


def script_of(s):
    sc = scripts_in(s)
    if not sc:
        return "none"
    return next(iter(sc)) if len(sc) == 1 else "mixed"


def has_cyrillic(s):
    return "cyrillic" in scripts_in(s)


def has_non_latin(s):
    return bool(scripts_in(s) - {"latin"})


# ------------------------------------------------------------------ transliteration
_CMAP = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґў",
                 ["a", "b", "v", "g", "d", "e", "yo", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f",
                  "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya", "i", "yi", "ye", "g", "u"]))
_SUFFIX = [("ский", "sky"), ("цкий", "tsky"), ("ский", "sky"), ("ий", "y"), ("ый", "y"), ("ой", "oy"), ("ей", "ey"),
           ("ай", "ay"), ("уй", "uy"), ("ия", "ia")]
_CYR_WORD = re.compile(r"[А-Яа-яЁёІіЇїЄєҐґЎў]+")


def _tr_core(w):
    out = []
    for i, ch in enumerate(w):
        if ch == "ё" and i > 0 and w[i - 1] in "жчшщ":
            out.append("o")
        elif ch in "её" and i > 0 and w[i - 1] == "ь":
            out.append("ye" if ch == "е" else "yo")
        else:
            out.append(_CMAP.get(ch, ch))
    return "".join(out)


def _translit_word(word):
    w = word.lower()
    out = None
    for suf, rep in _SUFFIX:
        if w.endswith(suf) and len(w) > len(suf):
            out = _tr_core(w[: -len(suf)]) + rep
            break
    if out is None:
        out = _tr_core(w)
    if len(word) > 1 and word.isupper():
        return out.upper()
    if word[0].isupper():
        return out[:1].upper() + out[1:]
    return out


def translit(s):
    return _CYR_WORD.sub(lambda m: _translit_word(m.group(0)), s or "")


# ------------------------------------------------------------------ homoglyphs
_C2L = dict(zip("аеорсухіјѕАВЕКМНОРСТХІЈЅУ", "aeopcyxijsABEKMHOPCTXIJSY"))
_L2C = {v: k for k, v in _C2L.items()}
_L2C.update({"y": "у", "Y": "У"})


def fix_homoglyphs(s):
    """Convert lookalike letters of the minority script inside a word to the majority script. Returns (text, changed)."""
    if not s:
        return s, False
    tokens = re.split(r"(\s+)", s)
    pure = {"latin": 0, "cyrillic": 0}
    for t in tokens:
        sc = scripts_in(t)
        if len(sc) == 1 and next(iter(sc)) in pure:
            pure[next(iter(sc))] += 1
    name_major = "cyrillic" if pure["cyrillic"] > pure["latin"] else "latin"
    changed = False
    res = []
    for t in tokens:
        sc = scripts_in(t)
        if {"latin", "cyrillic"} <= sc:
            nl = sum(1 for c in t if _script_of_char(c) == "latin")
            nc = sum(1 for c in t if _script_of_char(c) == "cyrillic")
            major = "latin" if nl > nc else "cyrillic" if nc > nl else name_major
            table = _C2L if major == "latin" else _L2C
            minor_script = "cyrillic" if major == "latin" else "latin"
            if all((_script_of_char(c) != minor_script) or (c in table) for c in t):
                t2 = "".join(table.get(c, c) if _script_of_char(c) == minor_script else c for c in t)
                if t2 != t:
                    changed = True; t = t2
        res.append(t)
    return "".join(res), changed


# ------------------------------------------------------------------ nicknames
_GROUPS = """
alexander: alex sasha sashka sanya shura aleksandr alexandr oleksandr alexandre alessandro sandro
alexey: alexei aleksey aleksei lesha lyosha lyokha leha lekha alyosha aliosha oleksiy
anastasia: nastya nastia anastasiia anastasya anastasiya asya stasya
ekaterina: katya kate katerina katherine catherine katia kat yekaterina
elena: lena helen helena yelena alena alyona alona
daria: dasha darya dariya
maria: masha mariia mariya mary marie manya
pavel: pasha paul pavlik
dmitry: dima dmitriy dmitrii dmitri dimon mitya
evgeny: zhenya zheka evgeniy eugene evgenii yevgeny evgeni
vladimir: vova volodya vovka
vladislav: vlad slava vladik
konstantin: kostya kostia kosta
mikhail: misha mikha michael mike mikhael
kirill: kirya cyril
stanislav: stas
yulia: julia yuliya yulya yuliia julie
olga: olya olia
galina: galya galia
anna: anya anja annie hanna anyuta ania
natalya: natasha natalia nataliya natalie natali
valeria: lera valerie valeriya
polina: polya polinka
ksenia: ksyusha kseniya xenia ksusha
ivan: vanya vanek
maxim: max maksim maksym
nikolay: kolya nikolai nikolas nicholas
viktoria: vika victoria viktoriya
sofia: sonya sofya sophie sophia sofiya
tatyana: tanya tatiana tatjana
ilya: ilia
sergey: sergei serezha seryozha serge
artem: artyom artiom tyoma
daniil: danila danya danil daniel dan danny
elizaveta: liza lisa elizabeth liz
roman: roma romych
grigory: grisha grigoriy gregory greg
andrey: andrei andrew andryusha
vitaly: vitaliy vitalya vitalik
valery: valeriy valera
yuri: yury yuriy yura
georgy: zhora gosha george
egor: yegor
boris: borya
leonid: lenya
anton: antoshka
denis: denys
timofey: tima timothy
nikita: nikitka
veronika: veronica nika veronichka
lidia: lida lidiya
lyudmila: lyuda
nadezhda: nadya nadia
svetlana: sveta
irina: ira irisha
lyubov: lyuba
margarita: rita margo
yaroslav: yarik
pyotr: petr peter pete petya
benjamin: ben benny
robert: bob rob bobby robbie
william: bill will billy
james: jim jimmy jamie
thomas: tom tommy
richard: rick rich
joseph: joe joey
christopher: chris
matthew: matt
samuel: sam
anthony: tony
edward: ed eddie ted
david: dave
jonathan: jon
stephen: steve steven
jennifer: jen jenny
jessica: jess
rebecca: becky
susan: sue
margaret: maggie meg
patricia: pat patty
"""
NICK = {}
for _line in _GROUPS.strip().splitlines():
    _c, _v = _line.split(":")
    _c = _c.strip(); NICK.setdefault(_c, _c)
    for _x in _v.split():
        NICK.setdefault(_x, _c)

# Russian first name -> natural English spelling (used by english_proposal; fallback is plain transliteration)
_EN_FIRST_RAW = """
александр=Alexander алексей=Alexey андрей=Andrey антон=Anton артем=Artem артём=Artem арсений=Arseny артур=Artur борис=Boris вадим=Vadim
валентин=Valentin валерий=Valery василий=Vasily виктор=Viktor виталий=Vitaly владимир=Vladimir владислав=Vladislav вячеслав=Vyacheslav
геннадий=Gennady георгий=Georgy глеб=Gleb григорий=Grigory данил=Danil даниил=Daniil денис=Denis дмитрий=Dmitry евгений=Evgeny егор=Egor
иван=Ivan игорь=Igor илья=Ilya кирилл=Kirill константин=Konstantin лев=Lev леонид=Leonid максим=Maxim матвей=Matvey михаил=Mikhail
никита=Nikita николай=Nikolay олег=Oleg павел=Pavel петр=Pyotr пётр=Pyotr роман=Roman руслан=Ruslan сергей=Sergey станислав=Stanislav
степан=Stepan тимофей=Timofey тимур=Timur федор=Fedor фёдор=Fyodor филипп=Philip юрий=Yuri ярослав=Yaroslav яромир=Yaromir
саша=Sasha шура=Shura леша=Lesha лёша=Lyosha алёша=Alyosha андрюша=Andryusha ваня=Vanya ванёк=Vanya ванек=Vanya вова=Vova вовка=Vovka
володя=Volodya витя=Vitya вася=Vasya гена=Gena гоша=Gosha гриша=Grisha даня=Danya дима=Dima женя=Zhenya жека=Zheka коля=Kolya
костя=Kostya лёва=Lyova лёня=Lyonya макс=Max миша=Misha миха=Mikha паша=Pasha петя=Petya рома=Roma серёжа=Seryozha сережа=Seryozha
слава=Slava стас=Stas тёма=Tyoma тема=Tema федя=Fedya юра=Yura яша=Yasha дэн=Den ден=Den леха=Lyokha леха=Lyokha ванька=Vanya
александра=Alexandra алёна=Alyona алена=Alena алина=Alina алиса=Alisa алла=Alla анастасия=Anastasia анжела=Angela анжелика=Anzhelika
анна=Anna валентина=Valentina валерия=Valeria вера=Vera вероника=Veronika виктория=Victoria галина=Galina дарья=Daria дарьяна=Daryana
диана=Diana евгения=Evgenia екатерина=Ekaterina елена=Elena елизавета=Elizaveta жанна=Zhanna зоя=Zoya инна=Inna ирина=Irina
карина=Karina кира=Kira ксения=Ksenia лариса=Larisa лидия=Lidia лилия=Lilia любовь=Lyubov людмила=Lyudmila маргарита=Margarita
марина=Marina мария=Maria милана=Milana надежда=Nadezhda наталья=Natalya наталия=Natalia нина=Nina оксана=Oksana ольга=Olga
полина=Polina раиса=Raisa светлана=Svetlana софия=Sofia софья=Sofya таисия=Taisia тамара=Tamara татьяна=Tatyana ульяна=Ulyana юлия=Yulia
яна=Yana аня=Anya ася=Asya вика=Vika вероничка=Veronika галя=Galya даша=Dasha катя=Katya ксюша=Ksyusha лена=Lena лера=Lera лиза=Liza
лика=Lika лида=Lida люда=Lyuda маша=Masha мила=Mila мира=Mira надя=Nadya наташа=Natasha ника=Nika оля=Olya поля=Polya рита=Rita
света=Sveta соня=Sonya таня=Tanya тёна=Tyona юля=Yulia элька=Elka эля=Elya настя=Nastya ира=Ira
"""
EN_FIRST = dict(p.split("=") for p in _EN_FIRST_RAW.split())
FIRST_NAMES = set(NICK) | set(NICK.values()) | {v.lower() for v in EN_FIRST.values()} | {translit(k).lower() for k in EN_FIRST}

# relationship / role words (Cyrillic stem -> English), these leave the name and go to the company/note field
RELATION = {
    "мама": "Mom", "мамочка": "Mom", "мам": "Mom", "папа": "Dad", "папочка": "Dad", "бабушка": "Grandmother", "бабуля": "Grandmother",
    "дедушка": "Grandfather", "дедуля": "Grandpa", "дед": "Grandpa", "брат": "Brother", "сестра": "Sister", "сестрёнка": "Sister",
    "дядя": "Uncle", "тётя": "Aunt", "тетя": "Aunt", "муж": "Husband", "жена": "Wife", "сын": "Son", "дочь": "Daughter", "тесть": "Father-in-law",
    "тёща": "Mother-in-law", "теща": "Mother-in-law", "свекровь": "Mother-in-law", "племянник": "Nephew", "племянница": "Niece",
    "крёстный": "Godfather", "крестный": "Godfather", "квартира": "Apartment", "хозяйка": "Landlady", "хозяин": "Landlord",
    "арендодатель": "Landlord", "риэлтор": "Realtor", "риелтор": "Realtor", "личный": "Personal", "личный номер": "Personal", "рабочий": "Work",
    "врач": "Doctor", "доктор": "Doctor", "стоматолог": "Dentist", "юрист": "Lawyer", "нотариус": "Notary", "бухгалтер": "Accountant",
    "няня": "Nanny", "репетитор": "Tutor", "тренер": "Coach", "водитель": "Driver", "сосед": "Neighbor", "соседка": "Neighbor",
    "начальник": "Boss", "коллега": "Colleague", "друг": "Friend", "подруга": "Friend", "одноклассник": "Classmate", "однокурсник": "Classmate",
}
# service words (only used to translate, not to split)
SERVICE_EN = {
    "шлагбаум": "Gate", "такси": "Taxi", "ремонт": "Repair", "детсад": "Kindergarten", "садик": "Kindergarten", "домофон": "Intercom",
    "охрана": "Security", "парковка": "Parking", "стоянка": "Parking", "консьерж": "Concierge", "аптека": "Pharmacy", "доставка": "Delivery",
    "сантехник": "Plumber", "электрик": "Electrician", "клиника": "Clinic", "больница": "Hospital", "школа": "School", "банк": "Bank",
    "поддержка": "Support", "магазин": "Shop", "ресторан": "Restaurant", "кафе": "Cafe", "гараж": "Garage", "парадный": "Front",
    "комплекс": "Complex", "диспетчер": "Dispatcher", "автосервис": "Car service", "мастер": "Master", "салон": "Salon", "отель": "Hotel",
    "гостиница": "Hotel", "парикмахер": "Hairdresser", "клининг": "Cleaning", "эвакуатор": "Tow truck", "курьер": "Courier",
}

PARTICLES = {"van", "von", "de", "del", "della", "di", "da", "dos", "du", "le", "la", "bin", "ibn", "al", "el", "mc", "mac", "st", "ter", "ten"}
TITLES = {"mr", "mrs", "ms", "miss", "dr", "prof", "sir", "mme", "mister"}

_SURNAME_RE = re.compile(r"(ov|ova|ev|eva|yov|in|ina|yn|yna|sky|skaya|skiy|tsky|tskaya|ko|enko|uk|yuk|chuk|ak|yan|ian|dze|shvili|ich|ski|ska|ny|oy|ey|ii)$")
_PATRONYMIC_RE = re.compile(r"(ovich|evich|yevich|ovna|evna|yevna|ichna|inichna|ovych|ivna|ovitch)$")
_STEM_RE = re.compile(r"(skaya|skiy|skoy|sky|ova|eva|ina|yna|ov|ev|in|yn|aya|iy|ya|a|y|i)$")


def _strip_marks(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm_tokens(s):
    """Comparison tokens: homoglyph-fixed, transliterated, accent-stripped, lowercased."""
    s, _ = fix_homoglyphs(s or "")
    s = _strip_marks(translit(s)).lower().replace("'", "").replace("’", "")
    return [t for t in re.split(r"[^a-z0-9]+", s) if t]


def canon(t):
    return NICK.get(t, t)


def is_first_name(tok):
    return translit(tok).lower() in FIRST_NAMES


def looks_like_surname(tok):
    t = translit(tok).lower()
    return len(t) >= 4 and bool(_SURNAME_RE.search(t)) and t not in FIRST_NAMES


def is_patronymic(tok):
    t = translit(tok).lower()
    return len(t) >= 6 and bool(_PATRONYMIC_RE.search(t))


def surname_stem(t):
    m = _STEM_RE.search(t)
    return t[: m.start()] if m and m.start() >= 3 else t


def _sim(a, b):
    return difflib.SequenceMatcher(None, surname_stem(a), surname_stem(b)).ratio()


def _fields(x):
    if isinstance(x, str):
        return {"name": x, "first": "", "last": "", "nick": "", "org": ""}
    return {"name": x.get("name") or "", "first": x.get("first") or "", "last": x.get("last") or "",
            "nick": x.get("nick") or "", "org": x.get("org") or ""}


def _full(f):
    return " ".join(t for t in (f["first"], f["last"]) if t) or f["name"]


def core_tokens(full):
    toks = [t for t in norm_tokens(full) if t not in TITLES]
    if len(toks) > 2:
        c = [t for t in toks if not is_patronymic(t)]
        toks = c or toks
    return toks


def same_person(a, b):
    """Score how likely two name records are the same person. (score, why). >=0.8 is worth offering as a merge."""
    fa, fb = _fields(a), _fields(b)
    ta, tb = core_tokens(_full(fa)), core_tokens(_full(fb))
    if not ta or not tb:
        return 0.0, ""
    ca, cb = [canon(t) for t in ta], [canon(t) for t in tb]
    cross = ("cyrillic" in scripts_in(_full(fa))) != ("cyrillic" in scripts_in(_full(fb)))
    if len(ca) >= 2 and len(cb) >= 2:
        raw_eq = re.sub(r"\s+", " ", _full(fa)).strip().lower() == re.sub(r"\s+", " ", _full(fb)).strip().lower()
        if ta == tb:
            if raw_eq:
                return 1.0, "Same name"
            return 0.95, "Same name in Russian and English" if cross else "Same name (spelled differently)"
        if ca == cb:
            pair = next(((x, y) for x, y in zip(ta, tb) if x != y), None)
            return 0.93, ("Same name (%s = %s)" % (pair[0].title(), pair[1].title())) if pair else "Same name"
        if sorted(ca) == sorted(cb):
            return 0.92, "Same name, first and last swapped"
        for af, al in ((ca[0], ca[-1]), (ca[-1], ca[0])):
            for bf, bl in ((cb[0], cb[-1]), (cb[-1], cb[0])):
                if af == bf and _sim(al, bl) >= 0.85:
                    return 0.8, "Same first name, similar surname"
        for af, al in ((ta[0], ta[-1]), (ta[-1], ta[0])):
            for bf, bl in ((tb[0], tb[-1]), (tb[-1], tb[0])):
                if len(af) >= 5 and len(bf) >= 5 and difflib.SequenceMatcher(None, af, bf).ratio() >= 0.85 and _sim(al, bl) >= 0.95:
                    return 0.8, "Same surname, first name spelled almost the same"
        return 0.0, ""
    if len(ca) == 1 and len(cb) == 1:
        return (0.6, "Same first name only") if ca[0] == cb[0] else (0.0, "")
    single, other, fo = (ca[0], cb, fb) if len(ca) == 1 else (cb[0], ca, fa)
    nick = norm_tokens(fo["nick"])
    if nick and canon(nick[0]) == single:
        return 0.85, "'%s' is the nickname on the other card" % fo["nick"]
    if single == other[0] or single == other[-1]:
        return 0.55, "Only a first name"
    return 0.0, ""


# ------------------------------------------------------------------ proposals
def _title_tr(s):
    return translit(s)


def _en_first(tok):
    lo = tok.lower()
    return EN_FIRST.get(lo) or EN_FIRST.get(lo.replace("ё", "е")) or _title_tr(tok)


def _tokenise(s):
    return [t for t in re.findall(r"[^\s/«»\"“”()\[\]]+", s or "") if t]


def english_proposal(card):
    """Propose English first/last/org for a card whose name has Cyrillic. Returns dict(first,last,org,why) or None."""
    f = _fields(card)
    full0 = _full(f)
    if not has_cyrillic(full0):
        return None
    full, _ = fix_homoglyphs(full0)
    if not has_cyrillic(full):
        return None  # a Latin name with a stray Cyrillic lookalike letter: latin_fixes() handles it
    toks = _tokenise(full)
    if not toks:
        return None
    rel, apt, svc, name_toks, after_rel = [], None, [], [], []
    seen_rel = False
    for t in toks:
        lo = t.lower()
        m = re.fullmatch(r"кв\.?(\d+)", lo)
        if m:
            apt = "Apt " + m.group(1); continue
        if lo in RELATION:
            rel.append(RELATION[lo]); seen_rel = True; continue
        if seen_rel:
            after_rel.append(t); continue
        if lo in SERVICE_EN:
            svc.append(t)
        name_toks.append(t)
    why = []
    org_parts = []
    if rel and after_rel:
        qual = _title_tr(" ".join(after_rel))
        org_parts.append("%s (%s)" % (rel[0], qual) if name_toks else qual)
        why.append("relationship moved to the company field - check the spelling")
    elif rel:
        org_parts.extend(dict.fromkeys(rel))
        if name_toks:
            why.append("'%s' moved to the company field" % " ".join(t for t in toks if t.lower() in RELATION))
    if apt:
        org_parts.append(apt)
    # service names (Домофон Садик) -> translate word by word
    if name_toks and sum(1 for t in name_toks if t.lower() in SERVICE_EN) >= 1 and not any(is_first_name(t) for t in name_toks[:1]):
        words = [SERVICE_EN.get(t.lower()) or _title_tr(t) for t in name_toks]
        first, last = words[0], " ".join(words[1:])
        why.append("service name translated")
    elif not name_toks:
        first, last = (rel[0] if rel else _title_tr(toks[0])), ""
        org_parts = [p for p in org_parts if p not in rel]
        why.append("relationship word translated")
    else:
        nt = list(name_toks)
        pat = None
        if len(nt) == 2 and is_patronymic(nt[1]):
            first, last = _en_first(nt[0]) + " " + _title_tr(nt[1]), ""
            why.append("first name + patronymic kept together")
        else:
            if len(nt) >= 3 and is_patronymic(nt[1]):
                pat = _title_tr(nt[1]); nt = [nt[0]] + nt[2:]
            flip = len(nt) == 2 and looks_like_surname(nt[0]) and is_first_name(nt[1]) and not is_first_name(nt[0])
            if flip:
                nt = [nt[1], nt[0]]
                why.append("surname was first - flipped")
            first = _en_first(nt[0])
            last = " ".join(_title_tr(t) for t in nt[1:])
            if pat:
                org_parts.append(first + " " + pat)
                why.append("patronymic moved to the company field")
    org_old = f["org"]
    if org_old:
        org_parts.append(_title_tr(SERVICE_EN.get(org_old.lower()) or org_old) if has_cyrillic(org_old) else org_old)
    org = ", ".join(dict.fromkeys(p for p in org_parts if p))
    if not why:
        why.append("transliterated from Russian")
    if first == f["first"] and last == f["last"] and org == org_old:
        return None
    return {"first": first, "last": last, "org": org, "why": "; ".join(why)}


def latin_fixes(card):
    """Fixes for everyone, in any script setting: homoglyphs, full name stuffed in the first field, 'Lastname Firstname'.
    Returns dict(first,last,why) or None. Never touches Cyrillic names (see english_proposal)."""
    f = _fields(card)
    first, last = f["first"], f["last"]
    if not first and not last:
        return None
    why = []
    nf, c1 = fix_homoglyphs(first); nl, c2 = fix_homoglyphs(last)
    if c1 or c2:
        first, last = nf, nl; why.append("Cyrillic lookalike letters inside a Latin name")
    if has_cyrillic(first + " " + last):
        return {"first": first, "last": last, "why": "; ".join(why)} if why and (first, last) != (f["first"], f["last"]) else None
    toks = (first + " " + last).split()
    if len(toks) >= 3 and toks[0].rstrip(".").lower() in TITLES:
        first, last = toks[1], " ".join(toks[2:]); why.append("title '%s' removed" % toks[0]); toks = [first] + last.split()
    elif not last and len(first.split()) >= 2:
        t = first.split()
        if len(t) == 2 and not is_first_name(t[1]) and not is_patronymic(t[1]) and t[0].lower() not in PARTICLES and len(t[1]) >= 2 \
                and (is_first_name(t[0]) or looks_like_surname(t[1])):
            first, last = t[0], t[1]; why.append("full name was in the first-name field")
        elif len(t) == 3 and t[1].lower() in PARTICLES:
            first, last = t[0], " ".join(t[1:]); why.append("full name was in the first-name field")
        elif len(t) == 3 and is_patronymic(t[1]) and not is_first_name(t[2]):
            first, last = t[0] + " " + t[1], t[2]; why.append("full name was in the first-name field")
        toks = (first + " " + last).split()
    if len(toks) == 2 and looks_like_surname(toks[0]) and is_first_name(toks[1]) and not is_first_name(toks[0]):
        first, last = toks[1], toks[0]; why.append("surname was first - flipped")
    if why and (first, last) != (f["first"], f["last"]):
        return {"first": first, "last": last, "why": "; ".join(dict.fromkeys(why))}
    return None
