"""Raw downloads of the older events (data/history/labs, made by scripts/labs_scrape.py) -> small tables in data/history.
usage: python build.py            events without all their lists yet are left out and named"""
import csv, glob, gzip, io, json, os, sys, collections
import pandas as pd
from cards import db, key, missing, DATA
RAW = os.path.join(DATA, "history", "labs"); OUT = os.path.join(DATA, "history")
FORMATS = [("SFA", 1, 1), ("SCR", 2, 9), ("SSP", 10, 17), ("PRE", 18, 24), ("JTG", 25, 33), ("DRI", 34, 34), ("BLK", 35, 38), ("MEG", 39, 46), ("PFL", 47, 51), ("ASC", 52, 61)]      # newest legal set; checked against the lists below
def fmt(tid): return next(f for f, a, b in FORMATS if a <= int(tid) <= b)
def write(name, rows, cols):
    p = os.path.join(OUT, name + ".csv.gz")
    with open(p + ".tmp", "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as z, io.TextIOWrapper(z, encoding="utf-8", newline="") as t: w = csv.writer(t, lineterminator="\n"); w.writerow(cols); w.writerows(rows)
    os.replace(p + ".tmp", p); print(f"{name:12s} {len(rows):9,} rows {os.path.getsize(p) / 1e6:6.1f} MB")
def main(partial=False):
    E, P, L, M, seen, late, unknown = [], [], [], [], {}, [], collections.Counter(); has = collections.defaultdict(collections.Counter)
    for d in sorted(glob.glob(os.path.join(RAW, "0*"))):
        tid = os.path.basename(d); rd = lambda n: json.load(open(os.path.join(d, n + ".json"), encoding="utf-8")) if os.path.exists(os.path.join(d, n + ".json")) else None; meta, st, dk, pr, li = map(rd, ("tournament", "standings", "decks", "pairings", "decklists")); n = 0
        if not (meta and st and dk and pr): late.append(tid + " (results)"); continue
        want = sum(1 for p in st if p.get("decklist")); got = sum(1 for v in (li or {}).values() if v); gone = [r for r in range(1, (meta.get("round") or 0) + 1) if not pr.get(str(r))]
        if gone: late.append(f"{tid} (rounds {gone})")
        if got < want: late.append(f"{tid} ({got} of {want} lists)")
        if got < .98 * want and not partial: continue
        sup = {x["identifier"]: x for x in dk}
        for p in st:
            x = sup.get(p.get("deck_id") or "", {}); v = (li or {}).get(str(p["tp_id"])); P.append([tid, p["tp_id"], p.get("player_id"), p["name"], p.get("country"), p["placement"], p["wins"], p["losses"], p["ties"], p["points"], p.get("day2") or 0, p.get("topcut") or 0, p.get("dropped") or 0, p.get("drop_round"), p.get("deck_id"), p.get("deck_name"), x.get("sup_identifier", p.get("deck_id")), x.get("sup_name", p.get("deck_name")), int(bool(v))])
            if not v: continue
            n += 1; sets = set()
            for cat in ("pokemon", "trainer", "energy"):
                for c in v.get(cat, []):
                    k = seen.get((cat, c["name"], c["set"], c["number"])) or seen.setdefault((cat, c["name"], c["set"], c["number"]), key(cat, c["name"], c["set"], c["number"])); L.append([tid, p["tp_id"], cat, k, c["name"], c["set"], c["number"], c["count"]]); sets.add(c["set"])
                    if cat == "pokemon" and missing(c["set"], c["number"], c["name"]): unknown[(c["name"], c["set"], c["number"])] += 1
            has[tid].update(sets)
        for r, ms in pr.items():
            for m in ms:
                if not m.get("player2"): continue
                w = m.get("winner"); M.append([tid, int(r), m["player1"], m["player2"], m.get("p1_deck"), m.get("p2_deck"), "p1" if w == m["player1"] else "p2" if w == m["player2"] else "tie" if w == 0 else "dl" if w == -1 else str(w)])
        E.append([tid, meta["type"], meta["city"], meta["date"], meta["players"], meta.get("round"), n, fmt(tid), " ".join(f"{s}:{c / max(n, 1):.2f}" for s, c in has[tid].most_common(14))])
    C = {}
    for (cat, name, s, n), k in seen.items():
        if k in C: continue
        f = db.facts(s, n, name) or {}; C[k] = [k, name, cat, s, n, db.mark(s, n, name) or "", ",".join(f.get("subtypes") or []), f.get("hp", ""), ",".join(f.get("types") or []), f.get("retreat", ""), ",".join(f.get("weak") or []), f.get("evolves_from", ""), db.basic_of(name) if f.get("evolves_from") else "", ";".join(f.get("effects") or [])]
    tag = "part_" if partial else ""; write(tag + "events", E, "tid type city date players rounds n_lists window sets".split()); write(tag + "players", P, "tid tp_id player_id name country placement wins losses ties points day2 topcut dropped drop_round deck_id deck_name sup_id sup_name has_list".split()); write(tag + "list_cards", L, "tid tp_id cat card_key name set number count".split()); write(tag + "matches", M, "tid round p1 p2 p1_deck p2_deck result".split()); write(tag + "cards", [C[k] for k in sorted(C)], "card_key name cat set number mark subtypes hp types retreat weak evolves_from basic effects".split())
    print("events", len(E), "| not complete:", ", ".join(late) or "none"); print("Pokémon prints without card text:", unknown.most_common(20))
if __name__ == "__main__": main("part" in sys.argv[1:])
