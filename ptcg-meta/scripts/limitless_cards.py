"""Fetch Limitless card pages for every (set, number) seen in scraped lists; cache prints + mark.
Usage: python3 -I limitless_cards.py DATADIR [CARDS_CSV]
With CARDS_CSV (a processed cards.csv or cards.csv.gz), the cached pages of every card it marks as rotating are fetched
again, so reprints released since the last run (which can make a card legal after rotation) are picked up, and the
pages of any print of those cards whose regulation mark is still unknown. Japanese pages are always fetched again: the
card may have been released in English since.
"""
import csv, gzip, io, json, os, re, sys, time, html, glob, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carddb import CardDB
D = sys.argv[1]
CACHE = os.path.join(D, "cards", "limitless_cache.json")
def get(path):
    for i in range(5):
        try:
            req = urllib.request.Request("https://limitlesstcg.com" + path, headers={"User-Agent": "Mozilla/5.0 (ptcg-meta-research)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(2 * (2 ** i))
    return ""
def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
def parse(s):
    out = {}
    m = re.search(r"([A-Z]) Regulation Mark", s)
    out["mark"] = m.group(1) if m else None
    m = re.search(r'<span class="card-text-name">(.*?)</span>', s, re.S)
    out["name"] = text(m.group(1)) if m else None
    m = re.search(r'<p class="card-text-type">(.*?)</p>', s, re.S)
    out["type_line"] = text(m.group(1)) if m else None
    sec = re.findall(r'<div class="card-text-section">(.*?)</div>\s*(?=<div class="card-text-section">|</div>)', s, re.S)
    out["text"] = [text(x) for x in sec]
    prints = {"int": [], "jp": []}
    m = re.search(r'<table class="card-prints-versions">(.*?)</table>', s, re.S)
    kind = "int"
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1) if m else "", re.S):
        if "JP. Prints" in row:
            kind = "jp"; continue
        if "<th" in row or "jp-print-toggle" in row:
            continue
        href = re.search(r'href="/cards/(?:en/|jp/)?([^/"]+)/([^"/?]+)(?:\?[^"]*)?"', row)      # Japanese pages link /cards/en/SET/N and /cards/jp/SET/N?translate=en
        if href:
            prints[kind].append({"set": href.group(1), "number": href.group(2)})
        else:
            num = re.search(r'#(\S+?)<', row)
            prints[kind].append({"current": True, "setname": text(row.split("<span")[0]), "number": num.group(1) if num else None})
    out["prints"] = prints
    return out
def seen_cards():
    """(name, set, number) of every card in the raw lists."""
    keys = set()
    for f in glob.glob(os.path.join(D, "labs", "*", "decklists.json")):
        for dl in json.load(open(f)).values():
            if not dl: continue
            for cat in ("pokemon", "trainer", "energy"):
                for c in dl.get(cat, []):
                    keys.add((c["name"], c["set"], c["number"]))
    for f in glob.glob(os.path.join(D, "jp", "major_*.json")):
        for l in json.load(open(f))["lists"]:
            for c in l["cards"]:
                keys.add((c["name"], c["set"], c["number"]))
    f = os.path.join(D, "jp", "cityleague_lists.json")
    if os.path.exists(f):
        for ev in json.load(open(f)).values():
            for e in ev["entries"]:
                for c in e.get("cards", []):
                    keys.add((c["name"], c["set"], c["number"]))
    return keys
def read_csv(p):
    if not os.path.exists(p): return []
    with (gzip.open(p) if p.endswith(".gz") else open(p, "rb")) as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", newline="")))
db = CardDB(D)                             # reads the cached pages, and knows which cards are Japanese (CardDB.lang_of)
cache = db.lcache
import threading
from concurrent.futures import ThreadPoolExecutor
lock = threading.Lock()
def work(k):
    lang, st, num = k
    path = f"/cards/{st}/{num}" if lang == "en" else f"/cards/jp/{st}/{num}?translate=en"
    s = get(path)
    page = parse(s) if s else None
    with lock:
        if page and page["name"]: cache["|".join(k)] = page
        else: failed.append(k)              # keep the old copy, if any; a missing page is tried again next time
    time.sleep(0.4)
failed = []
def fetch(todo, what):
    print(len(todo), what, flush=True)
    with ThreadPoolExecutor(3) as ex:
        for i, _ in enumerate(ex.map(work, sorted(todo))):
            if i % 100 == 99: print(" ", i + 1, flush=True)
    json.dump(cache, open(CACHE, "w"))
def missing(cards):
    return {k for k in ((db.lang_of(s, n, nm), s, n) for nm, s, n in cards) if not cache.get("|".join(k))}
seen = seen_cards()
rows = read_csv(sys.argv[2]) if len(sys.argv) > 2 else []
seen |= {(r["name"], r["set"], r["number"]) for r in rows}
print(len(seen), "cards seen")
# twice: a code shared by both languages can only be recognised as Japanese once the English page is there
fetch(missing(seen), "cards without a page"); fetch(missing(seen), "Japanese cards under a shared set code")
fetch({tuple(k.split("|")) for k, v in cache.items() if k.startswith("jp|") and v}, "Japanese pages to read again")
rot = {(db.lang_of(r["set"], r["number"], r["name"]), r["set"], r["number"]) for r in rows if r["legal_post"] == "0"}
if rot:
    fetch(rot, "rotating cards to re-check for new reprints")
    unk = {("en", p["set"], p["number"]) for k in rot for p in (cache.get("|".join(k)) or {"prints": {"int": []}})["prints"]["int"]
           if not p.get("current") and not db.mark(p["set"], p["number"])}
    fetch(unk, "prints of rotating cards with no known mark")
print("done", len(cache), "pages;", "not loaded, run again: " + ", ".join("|".join(k) for k in failed) if failed else "nothing missing")
