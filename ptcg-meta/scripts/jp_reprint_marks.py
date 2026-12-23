"""For every card flagged as rotating (legal_post=0), fetch marks of its JP prints in Mega-era sets
to see whether Japan already has an I/J/K reprint (=> international reprint likely).
Usage: python3 -I jp_reprint_marks.py DATADIR
"""
import csv, json, os, re, sys, time, urllib.request
D = sys.argv[1]
cache_p = os.path.join(D, "cards", "jp_print_marks.json")
cache = json.load(open(cache_p)) if os.path.exists(cache_p) else {}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carddb import CardDB
lc = CardDB(D).lcache
rows = list(csv.DictReader(open(os.path.join(D, "processed", "cards.csv"))))
MEGA = re.compile(r"^(M\d+[a-zA-Z]?|MA|MBD|MBG|MC|MEE|MEM|MEZ|MF|MG|MP|MP1)$")     # every Mega-era Japanese set code
todo, wanted = set(), set()
for r in rows:
    if r["legal_post"] == "1":
        continue
    l = lc.get(f'{r["lang"]}|{r["set"]}|{r["number"]}')
    if not l:
        continue
    for p in l["prints"]["jp"]:
        if p.get("set") and MEGA.match(p["set"]):
            wanted.add(f'{p["set"]}|{p["number"]}')
            if not cache.get(f'{p["set"]}|{p["number"]}'): todo.add((p["set"], p["number"]))
print(len(todo), "jp prints to check", flush=True)
for i, (s, n) in enumerate(sorted(todo)):
    for k in range(4):
        try:
            req = urllib.request.Request(f"https://limitlesstcg.com/cards/jp/{s}/{n}", headers={"User-Agent": "Mozilla/5.0 (ptcg-meta-research)"})
            html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
            m = re.search(r"([A-Z]) Regulation Mark", html)
            cache[f"{s}|{n}"] = m.group(1) if m else None
            break
        except Exception:
            time.sleep(2 ** k)
    time.sleep(0.4)
    if i % 40 == 39:
        json.dump(cache, open(cache_p, "w")); print(i + 1, flush=True)
cache = {k: v for k, v in sorted(cache.items()) if k in wanted}
json.dump(cache, open(cache_p, "w"))
from collections import Counter
print(Counter(cache.values()))
