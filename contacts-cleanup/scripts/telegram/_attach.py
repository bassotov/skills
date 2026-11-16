"""CardIndex: find the EXISTING address-book card a Telegram person already is (so we attach instead of duplicating).

Order: Telegram link on the card (unique) -> same number (unique, names not totally different)
       -> loose name match (unique): same(), "Stas B" ~ "Stas Belov", identical one-word name.
"""
from collections import defaultdict

import _common as C
import _names as N
from match import card_keys


class CardIndex:
    def __init__(self, cards, prev_cards=None):
        prev_cards = prev_cards or {}
        self.cards = {c["id"]: c for c in cards}
        self.by_phone, self.by_user, self.by_uid = defaultdict(set), defaultdict(set), defaultdict(set)
        self.keys = {}
        for c in cards:
            pn = []
            for old in prev_cards.get(c["id"], []):
                pn += [(old["name"], "prev"), (old["nick"], "nick")]
            self.keys[c["id"]] = card_keys(c, pn)
            for ph in c["phones"]:
                k = C.pkey(ph)
                if k:
                    self.by_phone[k].add(c["id"])
            for u in c["urls"]:
                t = C.parse_tg_url(u)
                if t and t[0] == "user":
                    self.by_user[t[1]].add(c["id"])
                elif t:
                    self.by_uid[t[1]].add(c["id"])

    def phone_owner(self, phone):
        k = C.pkey(phone)
        return sorted(self.by_phone.get(k, ())) if k else []

    def find(self, person):
        """-> (card, how) or None. Only unique matches count."""
        cs = set()
        for u in person.get("usernames") or []:
            cs |= self.by_user.get(u.lower(), set())
        if person.get("id"):
            cs |= self.by_uid.get(int(person["id"]), set())
        if len(cs) == 1:
            return self.cards[next(iter(cs))], "link"
        pkeys = C.person_key_names(person)
        owners = set()
        for pk in C.person_pkeys(person):
            owners |= self.by_phone.get(pk, set())
        if len(owners) == 1:
            cid = next(iter(owners))
            ks = [k for k, _ in self.keys[cid][0]] or self.keys[cid][1]
            if not pkeys or not ks or any(N.similar_any(a, b) or N.loose_same(a, b) for a in pkeys for b in ks):
                return self.cards[cid], "phone"
        hits = set()
        for cid, (ks, _org) in self.keys.items():
            if any(N.loose_same(p, ck) for p in pkeys for ck, _kind in ks):
                hits.add(cid)
        if len(hits) == 1:
            return self.cards[next(iter(hits))], "name"
        return None
