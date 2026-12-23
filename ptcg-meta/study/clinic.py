"""Step 8.  List clinic: grades a 60 against what has worked, and lists the single swaps the results favour most.
usage: python clinic.py                    fit on every event and write out/clinic.json (the page's tool reads it)
       python clinic.py list.txt Dragapult    grade one list (TCG Live export or "4 Dreepy ASC 158" lines)"""
import time, sys, unicodedata
from common import *
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
def fit():
    """The grader of step 3, trained on every event, with each pilot's record from all their other events."""
    import grader as g
    s = g.prepare(); Z = pilot_controls(s.P); Z = Z - pd.DataFrame(Z).groupby(cells(s.P)).transform("mean").values; beta, own = g.fit(s, np.ones(len(s.P), bool), s.o.max(), np.c_[s.F, Z]); return s.P, s.cid, s.X, s.job, s.info, s.ace, s.en, s.J, beta, s.F0, own
def prints(names, cid, info):
    """Every printing of the Pokémon whose name alone is ambiguous: 'SET NUMBER' -> card."""
    from carddb import CardDB
    db = CardDB(DATA); sig = lambda c: json.dumps([c["name"], c.get("hp"), [(a["name"], a.get("text")) for a in c.get("abilities") or []], [(a["name"], a.get("damage"), a.get("text"), a.get("cost")) for a in c.get("attacks") or []]], ensure_ascii=False).replace("’", "'"); by = {}; out = {}
    for (s, n), c in db.by_key.items():
        if c["name"] in names: by.setdefault(sig(c), []).append(f"{s} {n}")
    for i, k in enumerate(cid):
        if info["name"].iloc[i] in names and "[" in k: s, n = k[k.index("[") + 1:-1].split(" "); c = db.by_key.get((s, n)); out[f"{s} {n}"] = i; out.update({q: i for q in (by.get(sig(c), []) if c else [])})
    return out
def export():
    t = time.time(); P, cid, X, job, info, ace, en, J, beta, F, own = fit(); g = json.load(open(os.path.join(OUT, "grader.json"))); cg, co = g["slope_general"][0], g["slope_deck"][0]; cur = (P.window == "CUR").values; used = np.where(np.asarray((X[P.window.isin(["S27", "CUR"]).values] > 0).sum(0)).ravel() >= 3)[0]; new = {c: i for i, c in enumerate(used)}; D = []
    for d, n in P[cur].deck_id.value_counts().items():
        if n < 40 or d == "other" or d not in own: continue
        ix = np.where(cur & (P.deck_id == d).values)[0]; c, b, s = own[d]; x = X[ix].toarray(); mu = x.mean(0); far = np.abs(x - mu.round(2)).sum(1) / 2; gen = F[ix][:, :-1] @ beta[:-1] + far * beta[-1]; un = gen + x[:, c] @ b; med = ix[np.argmin(np.abs(x - mu).sum(1))]; eff = dict(zip(c, zip(b, s))); show = [k for k in used if mu[k] > 0 or k in eff]
        D.append(dict(id=d, name=P.deck_name.iloc[ix[0]], lists=int(n), meanRaw=un.mean(), away=round(float(np.median(far)), 1), kinds=round(float((x > 0).sum(1).mean()), 1), fours=round(float((x == 4).sum(1).mean()), 1), q=np.quantile(un - un.mean(), np.arange(0, 1.01, .05)).round(5), typical=[[new[k], int(X[med, k])] for k in np.where(X[med].toarray()[0] > 0)[0] if k in new], cards=[[new[k], round(float(mu[k]), 2), *([round(1e4 * float(z)) for z in eff[k]] if k in eff else [0, 0])] for k in show]))
    nm = info["name"].iloc[used]; amb = set(nm[info["cat"].iloc[used].eq("pokemon")][lambda s: s.duplicated(keep=False)]); pr = {k: new[v] for k, v in prints(amb, cid, info).items() if v in new}; jobs = list(J) + ["basic_poke"]
    C = [[info["name"].iloc[k], cid[k][cid[k].index("[") + 1:-1] if "[" in cid[k] else "", jobs.index(job[k]), int(ace[k]) + 2 * int(en[k])] for k in used]
    save = dict(jobs=jobs, beta=[round(float(v), 6) for v in beta], cg=cg, co=co, promised=[round(v, 5) for v in g["promised"]], real=[round(v, 5) for v in g["real"]], group=g["group"], cards=C, prints=pr, decks=D); f = lambda o: o.tolist() if isinstance(o, np.ndarray) else float(o); json.dump(save, open(os.path.join(OUT, "clinic.json"), "w", encoding="utf-8"), default=f, ensure_ascii=False, separators=(",", ":")); print("decks", len(D), "cards", len(C), "ambiguous printings", len(pr), "size KB", os.path.getsize(os.path.join(OUT, "clinic.json")) // 1024, round(time.time() - t, 1), "s"); return P, X, used
# ---- grading one list (the page's JavaScript does exactly the same) ------------------------------------------------
plain = lambda s: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s.replace("♀", "f").replace("♂", "m")).encode("ascii", "ignore").decode().lower()); SYM = dict(G="Grass", R="Fire", W="Water", L="Lightning", P="Psychic", F="Fighting", D="Darkness", M="Metal")
def read(text, K):
    by = {}; [by.setdefault(plain(c[0]), []).append(i) for i, c in enumerate(K["cards"])]; got = {}; unknown = []
    for line in text.splitlines():
        m = re.match(r"^\s*(\d+)x?\s+(.+?)\s*$", line)
        if not m: continue
        n, name = int(m[1]), re.sub(r"\{(\w)\}", lambda z: SYM.get(z[1], z[1]), m[2]); q = re.match(r"^(.*?)\s+([A-Z0-9]{2,4})\s+([A-Z]*\d+[a-z]?)(?:\s+PH)?$", name); setn = f"{q[2]} {q[3].lstrip('0')}" if q else ""; name = q[1] if q else name; key = plain(re.sub(r"^Basic (?=\w+ Energy)", "", name)); ids = by.get(key, []); i = K["prints"].get(setn) if setn in K["prints"] and K["prints"][setn] in ids else next((j for j in ids if K["cards"][j][1] == setn), None)
        if i is None and ids: i = max(ids, key=lambda j: K["avg"].get(j, 0))
        if i is None: unknown.append([n, name]); continue
        got[i] = got.get(i, 0) + n
    return got, unknown
def away_now(x, D): mu = {c[0]: c[1] for c in D["cards"]}; return sum(abs(x.get(i, 0) - mu.get(i, 0)) for i in set(x) | set(mu)) / 2
def value(x, D, K, raw=False):
    f = [0] * len(K["beta"]); own = 0; f[-1] = away_now(x, D); e = {c[0]: c[2] / 1e4 for c in D["cards"]}; q = len(K["jobs"]) - 1
    for i, n in x.items():
        if n <= 0: continue
        j, fl = K["cards"][i][2:]; own += n * e.get(i, 0); f[q] += 1; f[q + 1] += n == 4; f[q + 2] += n == 1 and fl == 0
        if j < q: f[j] += n
    g = sum(a * b for a, b in zip(f, K["beta"])); return g + own if raw else K["cg"] * g + K["co"] * own
def swaps(x, D, K, top=6):
    base = value(x, D, K); info = {c[0]: c for c in D["cards"]}; out = []
    adds = [i for i, a, b, s in D["cards"] if s and a >= .1 and (x.get(i, 0) < 4 or K["cards"][i][3] & 2) and not K["cards"][i][3] & 1]; cuts = [i for i, n in x.items() if n and i in info and info[i][3] and not K["cards"][i][3] & 1]
    for c in cuts:
        for a in adds:
            if a != c: y = dict(x); y[c] -= 1; y[a] = y.get(a, 0) + 1; out.append((value(y, D, K) - base, K["co"] * ((info[c][3] / 1e4) ** 2 + (info[a][3] / 1e4) ** 2) ** .5, c, a))
    out.sort(reverse=True); seen = set(); res = []
    for r in out:
        if r[2] in seen or r[3] in seen or r[0] <= 0: continue
        res.append(r); seen |= {r[2], r[3]}
        if len(res) == top: break
    return res
def grade(text, deck, K=None):
    K = K or json.load(open(os.path.join(OUT, "clinic.json"), encoding="utf-8")); D = next(d for d in K["decks"] if deck.lower() in (d["id"].lower(), d["name"].lower())); K["avg"] = {c[0]: c[1] for c in D["cards"]}; x, unk = read(text, K); r = value(x, D, K, True) - D["meanRaw"]; pct = float(np.interp(r, D["q"], np.arange(0, 1.01, .05))); real = float(np.interp(r, K["promised"], K["real"])); return dict(deck=D["name"], away=away_now(x, D), total=sum(x.values()), unknown=unk, raw=r, percentile=100 * pct, real=100 * real, swaps=[(round(100 * v, 2), round(100 * s, 2), K["cards"][c][0] + " " + K["cards"][c][1], K["cards"][a][0] + " " + K["cards"][a][1]) for v, s, c, a in swaps(x, D, K)])
if __name__ == "__main__":
    if len(sys.argv) > 2:
        g = grade(open(sys.argv[1], encoding="utf-8-sig").read(), sys.argv[2]); print(f"{g['deck']}: {g['total']} cards read" + (f", not recognised: {g['unknown']}" if g["unknown"] else "")); print(f"graded above {g['percentile']:.0f}% of current lists; lists graded like this did {g['real']:+.1f} win-rate points per match against the deck's middle lists, for the same person"); [print(f"   {v:+.1f} ± {s:.1f}   cut {c.strip()}  ->  add {a.strip()}") for v, s, c, a in g["swaps"]]
    else: export()
