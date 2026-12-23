"""Scrape JP major events (bulk decklist pages) and City League lists from limitlesstcg.com.
Usage: python3 -I jp_scrape.py OUTDIR SINCE(YYYY-MM-DD) MAJOR_IDS(comma, or "none") [HAVE_JP_LISTS_CSV] [MAX_EVENTS]
Resumable, and safe to run again later: the event index is re-read every time, so new City Leagues are picked up, and
events already in OUTDIR or in HAVE_JP_LISTS_CSV (a processed jp_lists.csv or .csv.gz) are skipped. Newest events first.
An event is saved only once every list on its page came back with cards; the others are tried again on the next run.
"""
import csv, datetime, gzip, html, io, json, os, re, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
OUT, SINCE = sys.argv[1], sys.argv[2]
MAJORS = [] if sys.argv[3] == "none" else sys.argv[3].split(",")
HAVE = sys.argv[4] if len(sys.argv) > 4 else None
MAX_EVENTS = int(sys.argv[5]) if len(sys.argv) > 5 else None
BASE = "https://limitlesstcg.com"
WORKERS, PAUSE = 3, 0.4          # polite: at most 3 pages at a time, with a pause after each one
def get(path):
    for i in range(5):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0 (ptcg-meta-research)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(2 * (2 ** i))
    return ""
def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
# Limitless reorders / adds attributes on decklist cards from time to time: read them by name
CARD_RE = re.compile(r'<div class="decklist-card"([^>]*)>.*?<span class="card-count">([^<]*)</span>\s*<span class="card-name">([^<]*)</span>', re.S)
def _attr(a, k):
    m = re.search(k + r'="([^"]*)"', a)
    return m.group(1) if m else ""
def parse_list_block(block):
    cards = []
    cols = re.split(r'<div class="decklist-column-heading">', block)
    for col in cols[1:]:
        heading = text(col.split("</div>", 1)[0])
        cat = "pokemon" if heading.startswith("Pok") else ("energy" if heading.startswith("Energy") else "trainer")
        for attrs, cnt, name in CARD_RE.findall(col):
            cards.append({"count": int(cnt), "name": html.unescape(name), "set": _attr(attrs, "data-set"),
                          "number": _attr(attrs, "data-number"), "lang": _attr(attrs, "data-lang"), "cat": cat})
    m = re.search(r'<div class="decklist-title">\s*(.*?)\s*<', block, re.S)
    return (text(m.group(1)) if m else None), cards
def load(p, default):
    if not os.path.exists(p): return default
    with open(p, encoding="utf-8") as f: return json.load(f)
def save(p, o):
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(o, f, ensure_ascii=False)
    os.replace(p + ".tmp", p)

os.makedirs(OUT, exist_ok=True)
# majors
for tid in MAJORS:
    p = os.path.join(OUT, f"major_{tid}.json")
    if os.path.exists(p):
        continue
    s = get(f"/tournaments/{tid}/decklists")
    title = text(re.search(r"<title>(.*?)</title>", s, re.S).group(1))
    parts = s.split('<div class="tournament-decklist">')[1:]
    lists = []
    for part in parts:
        label = text(re.search(r'data-toggle data-target="[^"]*">(.*?)</div>', part, re.S).group(1))
        deck, cards = parse_list_block(part)
        m = re.match(r"(\d+)\w*\s+(.*)", label)
        lists.append({"placing": int(m.group(1)) if m else None, "player": m.group(2) if m else label, "deck": deck, "cards": cards})
    save(p, {"id": tid, "title": title, "lists": lists})
    print("major", tid, title, len(lists), flush=True)
    time.sleep(1)

# city leagues: refresh the index back to SINCE and merge it with the saved one
idx_p = os.path.join(OUT, "cityleague_index.json")
events = {e["id"]: e for e in load(idx_p, [])}
page = 1
while True:
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", get(f"/tournaments/jp?show=100&page={page}"), re.S)[1:]
    stop = False
    for r in rows:
        link = re.search(r'href="(?:https://limitlesstcg.com)?/tournaments/jp/(\d+)"', r)
        cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        if not link or not cells:
            continue
        d = datetime.datetime.strptime(cells[0], "%d %b %y").date().isoformat()
        if d < SINCE:
            stop = True; continue
        events[link.group(1)] = {"id": link.group(1), "date": d, "pref": cells[1] if len(cells) > 1 else None, "shop": cells[2] if len(cells) > 2 else None}
    print("index page", page, len(events), flush=True)
    if stop or not rows:
        break
    page += 1; time.sleep(1)
events = sorted(events.values(), key=lambda e: (e["date"], int(e["id"])), reverse=True)
save(idx_p, events)

have = set()
if HAVE:
    f = gzip.open(HAVE) if HAVE.endswith(".gz") else open(HAVE, "rb")
    with io.TextIOWrapper(f, encoding="utf-8", newline="") as t:
        have = {r["uid"].split("-")[0][2:] for r in csv.DictReader(t) if r["kind"] == "cityleague"}
cl_p = os.path.join(OUT, "cityleague_lists.json")
done = load(cl_p, {})
todo = [e for e in events if e["date"] >= SINCE and e["id"] not in done and e["id"] not in have][:MAX_EVENTS]
print(len(events), "events since", SINCE, "|", len(done), "already downloaded,", len(have), "in", HAVE, "|", len(todo), "to fetch", flush=True)

def fetch_event(ev):
    """One event page. Returns its record, with the cards of each list still to be filled in, or None if it did not load."""
    s = get(f"/tournaments/jp/{ev['id']}")
    time.sleep(PAUSE)
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    if not m: return None
    entries = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", s, re.S)[1:]:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        if not cells:
            continue
        lm = re.search(r'/decks/list/jp/(\d+)', r)
        dm = re.search(r'/decks/(\d+)[^"]*"', r)
        place = text(cells[0])
        entries.append({"placing": int(place) if place.isdigit() else None, "player": text(cells[1]) if len(cells) > 1 else None,
                        "deck_id": dm.group(1) if dm else None, "icons": re.findall(r'<img class="pokemon"[^>]*alt="([^"]+)"', r), "deck": None,
                        "list_id": lm.group(1) if lm else None})
    return {**ev, "title": text(m.group(1)).replace(" – Limitless", ""), "entries": entries}
def fetch_list(e):
    e["deck"], e["cards"] = parse_list_block(get(f"/decks/list/jp/{e['list_id']}"))
    time.sleep(PAUSE)

failed, t0, n_lists = [], time.time(), 0
with ThreadPoolExecutor(WORKERS) as ex:
    for i in range(0, len(todo), 6):
        batch = todo[i:i + 6]
        recs = list(ex.map(fetch_event, batch))
        want = [e for r in recs if r for e in r["entries"] if e["list_id"]]
        list(ex.map(fetch_list, want)); n_lists += len(want)
        for ev, r in zip(batch, recs):
            if r and all(e.get("cards") for e in r["entries"] if e["list_id"]): done[ev["id"]] = r
            else: failed.append(ev["id"])
        save(cl_p, done)
        print(f"cityleague {min(i + 6, len(todo))}/{len(todo)} events ({batch[-1]['date']}), {n_lists} lists, {time.time() - t0:.0f}s, incomplete {len(failed)}", flush=True)
print("done", len(done), "events;", "incomplete, run again to retry: " + ", ".join(failed) if failed else "nothing incomplete", flush=True)
