"""One identity per card for lists of any age: prints with the same name, HP, Abilities and attacks are the same card.
Needs only the card text in data/cards (scripts/fetch_card_text.py).  Where the main tables already have a key for the card, that key is used."""
import json, os, re, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, "..", "..", "data"); sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
from carddb import CardDB, norm
db = CardDB(DATA); SIX = dict(encoding="utf-8")
def squash(s): return re.sub(r"[^a-z0-9+×x-]", "", (s or "").lower().replace("é", "e"))
def signature(c):
    return json.dumps([norm(c["name"]), c.get("hp"), [(squash(a["name"]), squash(a.get("text"))) for a in c.get("abilities") or []], [(squash(a["name"]), squash(a.get("damage")), squash(a.get("text")), sorted(a.get("cost") or [])) for a in c.get("attacks") or []]])
GROUP = {}; OF = {}
for (s, n), c in db.by_key.items():
    if c.get("supertype") == "Pokémon": k = signature(c); GROUP.setdefault(k, []).append((s, n)); OF[(s, n)] = k
KNOWN = {}
_c = pd.read_csv(os.path.join(DATA, "processed", "cards.csv.gz"), dtype=str, keep_default_na=False)
for r in _c[_c["cat"] == "pokemon"].itertuples():
    s, n = r.card_key[r.card_key.rindex("[") + 1:-1].split(" ")
    if (s, n) in OF: KNOWN.setdefault(OF[(s, n)], r.card_key)
    if (r.set, r.number) in OF: KNOWN.setdefault(OF[(r.set, r.number)], r.card_key)
def key(cat, name, s, n):
    """Trainers and Energy go by name, Pokémon by their text."""
    if cat != "pokemon": return name
    k = OF.get((s, str(n)))
    if k is None or norm(db.by_key[(s, str(n))]["name"]) != norm(name): return f"{name} [{s} {n}]"
    if k in KNOWN: return KNOWN[k]
    a, b = sorted(GROUP[k])[0]; return f"{name} [{a} {b}]"
def missing(s, n, name): return (s, str(n)) not in db.by_key or norm(db.by_key[(s, str(n))]["name"]) != norm(name)
if __name__ == "__main__":      # check against the main tables, whose keys come from Limitless's own list of reprints
    L = pd.read_csv(os.path.join(DATA, "processed", "list_cards.csv.gz"), dtype={"number": str}); u = L[L["cat"] == "pokemon"].groupby(["name", "set", "number", "card_key"])["count"].sum().reset_index(); u["mine"] = [key("pokemon", a, b, c) for a, b, c in zip(u.name, u.set, u.number)]
    print("Pokémon prints", len(u), "copies", int(u["count"].sum()), "| same key:", round((u.mine == u.card_key).mean(), 4), "of prints,", round(u["count"][u.mine == u.card_key].sum() / u["count"].sum(), 5), "of copies")
    a = u.groupby("card_key").mine.nunique(); b = u.groupby("mine").card_key.nunique(); print("cards split by text:", int((a > 1).sum()), "| cards merged by text:", int((b > 1).sum())); print(u[u.mine != u.card_key].sort_values("count", ascending=False).head(15).to_string())
