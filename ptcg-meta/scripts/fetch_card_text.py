"""Download the structured card text (HP, types, attacks, Abilities, Weakness, retreat, regulation mark) that the models read:
one file per English set from Sword & Shield on, from the pokemon-tcg-data repository, plus its list of sets.
Usage: python3 -I fetch_card_text.py DATADIR [all]
Only sets that are missing are fetched, and the six newest again (they get corrections); "all" fetches every set again.
"""
import json, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
C = os.path.join(sys.argv[1], "cards"); ALL = sys.argv[2:] == ["all"]
URL = "https://raw.githubusercontent.com/PokemonTCG/pokemon-tcg-data/master/"
def get(path):
    for i in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(URL + path, headers={"User-Agent": "ptcg-meta-research"}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None            # not published yet
        except Exception:
            pass
        time.sleep(2 ** i)
    return None
def save(name, raw):
    p = os.path.join(C, name); new = json.loads(raw)       # a broken download stops here and never replaces a good file
    if os.path.exists(p) and json.load(open(p, encoding="utf-8")) == new: return
    with open(p + ".tmp", "wb") as f: f.write(raw)
    os.replace(p + ".tmp", p)
os.makedirs(C, exist_ok=True)
raw = get("sets/en.json")
if raw: save("sets_en.json", raw)
sets = sorted(json.load(open(os.path.join(C, "sets_en.json"), encoding="utf-8")), key=lambda s: s["releaseDate"])
# set codes Limitless uses for English cards: anything else in a list is a Japanese set
p = os.path.join(C, "en_codes.json"); codes = set(json.load(open(p))) if os.path.exists(p) else {"SVP", "MEP", "MEE"}
json.dump(sorted(codes | {s["ptcgoCode"] for s in sets if s.get("ptcgoCode")}), open(p, "w"))
sets = [s["id"] for s in sets if s["releaseDate"] >= "2019/11/15"]      # from the Sword & Shield promos on
todo = [s for i, s in enumerate(sets) if ALL or i >= len(sets) - 6 or not os.path.exists(os.path.join(C, s + ".json"))]
def work(s):
    raw = get(f"cards/en/{s}.json")
    if raw: save(s + ".json", raw)
    return s, len(json.loads(raw)) if raw else None
with ThreadPoolExecutor(4) as ex: got = dict(ex.map(work, todo))
print(len(sets), "sets;", "fetched", {k: v for k, v in got.items() if v}, "| not available:", [k for k, v in got.items() if not v])
