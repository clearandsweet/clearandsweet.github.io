"""Normalize scraped Labs + JP data into tidy CSV tables.
Usage: python3 -I build_dataset.py DATADIR [BASE_PROCESSED_DIR]
With BASE_PROCESSED_DIR (an earlier processed/ folder), events and Japanese lists that are not in DATADIR's raw
downloads are carried over from it, and every card in them is re-keyed and re-checked for legality against the
current card data, so new reprints change old rows too. If DATADIR/labs/<tid> holds fresh standings.json and decks.json
for such an event (no decklists.json), its archetypes and player ids are updated from them: Limitless renames decks and
merges duplicate player profiles after the fact.
Outputs DATADIR/processed/{events,players,list_cards,matches,jp_lists,jp_list_cards,cards,decks}.csv
"""
import csv, gzip, io, json, os, sys, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carddb import CardDB
D = sys.argv[1]
P = os.path.join(D, "processed")
os.makedirs(P, exist_ok=True)
db = CardDB(D)

# set -> first legal date isn't published per event; we infer windows from card presence later.
def card_key(cat, name, setc, num):
    if cat != "pokemon":
        return name
    l = db.lim(setc, num, name)
    prints = []
    if l:
        for p in l["prints"]["int"]:
            prints.append((p.get("set") or setc, p.get("number") or num) if not p.get("current") else (setc, num))
    if not prints:
        prints = [(setc, num)]
    s, n = sorted(prints)[0]
    return f"{name} [{s} {n}]"

card_meta = {}
seen = {}
def note_card(cat, name, setc, num):
    if (cat, name, setc, num) in seen: return seen[(cat, name, setc, num)]
    key = seen[(cat, name, setc, num)] = card_key(cat, name, setc, num)
    if key not in card_meta:
        st = db.status(setc, num, name)
        c = db.facts(setc, num, name)
        card_meta[key] = {"card_key": key, "name": name, "cat": cat, "set": setc, "number": num, "lang": db.lang_of(setc, num, name),
                          "marks": "/".join(st["marks"]), "legal_post": int(st["legal_post"]),
                          "unknown_prints": ";".join(st["unknown"]),
                          "subtypes": ",".join(c.get("subtypes") or []), "supertype": c.get("supertype", ""),
                          "hp": c.get("hp", ""), "types": ",".join(c.get("types") or []), "retreat": c.get("retreat", ""),
                          "weak": ",".join(c.get("weak") or []), "resist": ",".join(c.get("resist") or []),
                          "evolves_from": c.get("evolves_from", ""), "basic": db.basic_of(name) if c.get("evolves_from") else "",
                          "effects": ";".join(c.get("effects") or []),
                          "in_english": int(db.lang_of(setc, num, name) == "en" or bool((db.lim(setc, num, name) or {"prints": {"int": []}})["prints"]["int"])),
                          "jp_prints": ";".join(sorted(set(db.jp_print_sets(setc, num, name))))}
    return key

events, players, lcards, matches = [], [], [], []
for tdir in sorted(glob.glob(os.path.join(D, "labs", "0*"))):
    tid = os.path.basename(tdir)
    if not os.path.exists(os.path.join(tdir, "decklists.json")):
        continue
    meta = json.load(open(os.path.join(tdir, "tournament.json")))
    st = json.load(open(os.path.join(tdir, "standings.json")))
    decks = {d["identifier"]: d for d in json.load(open(os.path.join(tdir, "decks.json")))}
    lists = json.load(open(os.path.join(tdir, "decklists.json")))
    events.append({"tid": tid, "type": meta["type"], "city": meta["city"], "date": meta["date"],
                   "players": meta["players"], "rounds": meta.get("round"), "n_lists": sum(1 for v in lists.values() if v)})
    for p in st:
        dk = decks.get(p.get("deck_id") or "", {})
        dl = lists.get(str(p["tp_id"]))
        players.append({"tid": tid, "tp_id": p["tp_id"], "player_id": p.get("player_id"), "name": p["name"], "country": p.get("country"),
                        "placement": p["placement"], "wins": p["wins"], "losses": p["losses"], "ties": p["ties"],
                        "points": p["points"], "day2": p.get("day2") or 0, "topcut": p.get("topcut") or 0,
                        "dropped": p.get("dropped") or 0, "drop_round": p.get("drop_round"),
                        "deck_id": p.get("deck_id"), "deck_name": p.get("deck_name"),
                        "sup_id": dk.get("sup_identifier", p.get("deck_id")), "sup_name": dk.get("sup_name", p.get("deck_name")),
                        "has_list": int(bool(dl))})
        if dl:
            for cat in ("pokemon", "trainer", "energy"):
                for c in dl.get(cat, []):
                    key = note_card(cat, c["name"], c["set"], c["number"])
                    lcards.append({"tid": tid, "tp_id": p["tp_id"], "cat": cat, "card_key": key, "name": c["name"],
                                   "set": c["set"], "number": c["number"], "count": c["count"]})
    pr = json.load(open(os.path.join(tdir, "pairings.json")))
    for rnd, ms in pr.items():
        for m in ms:
            if not m.get("player2"):
                continue
            w = m.get("winner")
            res = "p1" if w == m["player1"] else "p2" if w == m["player2"] else ("tie" if w == 0 else ("dl" if w == -1 else str(w)))
            matches.append({"tid": tid, "round": int(rnd), "table": m.get("table"), "p1": m["player1"], "p2": m["player2"],
                            "p1_deck": m.get("p1_deck"), "p2_deck": m.get("p2_deck"), "result": res,
                            "p1_record": m.get("player1_record"), "p2_record": m.get("player2_record")})

BASE = sys.argv[2] if len(sys.argv) > 2 else None
def _base(name):
    p = os.path.join(BASE, name)
    if not os.path.exists(p): p += ".gz"
    if not os.path.exists(p): return []
    with (gzip.open(p) if p.endswith(".gz") else open(p, "rb")) as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", newline="")))
if BASE:
    have = {e["tid"] for e in events}
    old_ev = [e for e in _base("events.csv") if e["tid"].zfill(4) not in have]
    keep = {e["tid"].zfill(4) for e in old_ev}
    for e in old_ev: e["tid"] = e["tid"].zfill(4)
    events = sorted(events + old_ev, key=lambda e: e["tid"])
    fresh, changed = {}, 0                 # (tid, tp_id) -> Limitless's current player id and archetype
    for tid in sorted(keep):
        sp, dp = (os.path.join(D, "labs", tid, x) for x in ("standings.json", "decks.json"))
        if not (os.path.exists(sp) and os.path.exists(dp)): continue
        decks = {d["identifier"]: d for d in json.load(open(dp))}
        for q in json.load(open(sp)):
            dk = decks.get(q.get("deck_id") or "", {})
            new = {"player_id": q.get("player_id"), "deck_id": q.get("deck_id"), "deck_name": q.get("deck_name"),
                   "sup_id": dk.get("sup_identifier", q.get("deck_id")), "sup_name": dk.get("sup_name", q.get("deck_name"))}
            fresh[(tid, str(q["tp_id"]))] = {k: "" if v is None else str(v) for k, v in new.items()}
    for r in _base("players.csv"):
        r["tid"] = r["tid"].zfill(4)
        if r["tid"] not in keep: continue
        new = fresh.get((r["tid"], r["tp_id"]))
        if new:
            if r["player_id"].split(".")[0] == new["player_id"]: new["player_id"] = r["player_id"]     # same id, written as 12.0
            changed += any(r[k] != v for k, v in new.items()); r.update(new)
        players.append(r)
    if fresh: print("updated the archetype or player id of", changed, "carried-over players", flush=True)
    for r in _base("list_cards.csv"):
        r["tid"] = r["tid"].zfill(4)
        if r["tid"] in keep:
            r["card_key"] = note_card(r["cat"], r["name"], r["set"], r["number"])
            lcards.append(r)
    for r in _base("matches.csv"):
        r["tid"] = r["tid"].zfill(4)
        if r["tid"] not in keep: continue
        for s in ("p1", "p2"):
            if (r["tid"], r[s]) in fresh: r[s + "_deck"] = fresh[(r["tid"], r[s])]["deck_id"]
        matches.append(r)
    print("carried over", len(keep), "events from", BASE, flush=True)

def wcsv(name, rows):
    if not rows: return
    p = os.path.join(P, name)                 # written next to the old table and swapped in, so BASE can be this same folder
    with open(p + ".tmp", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    os.replace(p + ".tmp", p)
wcsv("events.csv", events); wcsv("players.csv", players); wcsv("list_cards.csv", lcards); wcsv("matches.csv", matches)

# JP
jl, jc = [], []
for f in sorted(glob.glob(os.path.join(D, "jp", "major_*.json"))):
    d = json.load(open(f))
    for i, l in enumerate(d["lists"]):
        uid = f"major{d['id']}-{i}"
        jl.append({"uid": uid, "event": d["title"].replace(" - Decklists – Limitless", ""), "kind": "major", "date": "",
                   "placing": l["placing"], "player": l["player"], "deck": l["deck"]})
        for c in l["cards"]:
            key = note_card(c["cat"], c["name"], c["set"], c["number"])
            jc.append({"uid": uid, "cat": c["cat"], "card_key": key, "name": c["name"], "set": c["set"], "number": c["number"],
                       "count": c["count"]})
cl = {}
for f in ("cityleague_lists.json", "cityleague_lists_rev.json"):
    p = os.path.join(D, "jp", f)
    if os.path.exists(p):
        cl.update(json.load(open(p)))
for eid, ev in cl.items():
    for i, e in enumerate(ev["entries"]):
        if not e.get("cards"):
            continue
        uid = f"cl{eid}-{i}"
        jl.append({"uid": uid, "event": ev["title"], "kind": "cityleague", "date": ev["date"], "placing": e["placing"],
                   "player": e["player"], "deck": " ".join(e.get("icons") or []) or e.get("deck")})
        for c in e["cards"]:
            key = note_card(c["cat"], c["name"], c["set"], c["number"])
            jc.append({"uid": uid, "cat": c["cat"], "card_key": key, "name": c["name"], "set": c["set"], "number": c["number"],
                       "count": c["count"]})
if BASE:
    have = {r["uid"] for r in jl}
    old_l = [r for r in _base("jp_lists.csv") if r["uid"] not in have]
    keep = {r["uid"] for r in old_l}
    jl += old_l
    for r in _base("jp_list_cards.csv"):
        if r["uid"] in keep:
            r["card_key"] = note_card(r["cat"], r["name"], r["set"], r["number"])
            jc.append(r)
    print("carried over", len(keep), "Japanese lists", flush=True)
for r in jc: r["lang"] = db.lang_of(r["set"], r["number"], r["name"])      # Limitless tags every card in these lists "en"
wcsv("jp_lists.csv", jl); wcsv("jp_list_cards.csv", jc)
wcsv("cards.csv", sorted(card_meta.values(), key=lambda r: r["card_key"]))
# archetypes with the Pokémon icons Limitless shows for them (who a deck is named after); the newest event's wording wins
dk = {}
if BASE: dk = {r["deck_id"]: r for r in _base("decks.csv")}
for p in sorted(glob.glob(os.path.join(D, "labs", "0*", "decks.json"))):
    for d in json.load(open(p)):
        dk[d["identifier"]] = {"deck_id": d["identifier"], "deck_name": d.get("name"), "sup_id": d.get("sup_identifier", d["identifier"]),
                               "sup_name": d.get("sup_name", d.get("name")), "icons": d.get("icons") or ""}
wcsv("decks.csv", sorted(dk.values(), key=lambda r: r["deck_id"]))
print("events", len(events), "players", len(players), "list cards", len(lcards), "matches", len(matches),
      "jp lists", len(jl), "cards", len(card_meta))
