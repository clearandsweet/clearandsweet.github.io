"""Step 9.  Does the clinic's advice work?  And the list it would build for each deck.
For every event the advice is worked out from EARLIER events only: the best swaps from that deck's most typical list.  Then: how did people who already played those swaps do?"""
import time
from common import *
import clinic, grader as g
def tools(s, beta, own, d, rows, cg, co):
    """The clinic's tables for deck d, as they would have looked with the lists in `rows` as the newest ones."""
    x = s.X[rows].toarray(); mu = x.mean(0); c, b, se = own[d]; eff = dict(zip(c, zip(b, se))); show = np.where((mu > 0) | np.isin(np.arange(len(mu)), c))[0]; jobs = list(s.J) + ["basic_poke"]
    K = dict(jobs=jobs, beta=beta.tolist(), cg=cg, co=co, cards={int(i): [s.cid[i], "", jobs.index(s.job[i]), int(s.ace[i]) + 2 * int(s.en[i])] for i in show}); D = dict(cards=[[int(i), float(mu[i]), *([1e4 * float(z) for z in eff[i]] if i in eff else [0, 0])] for i in show])
    m = max(3, int(np.ceil(.05 * len(x)))); o = np.sort(x, 0); K["hi"] = o[-min(m, len(x))]; K["lo"] = o[min(m, len(x)) - 1]      # counts that at least 5% of these lists go up (or down) to
    med = x[np.argmin(np.abs(x - mu).sum(1))]; return K, D, {int(i): int(med[i]) for i in np.where(med > 0)[0]}, mu
def legal(y, s): return sum(v for i, v in y.items() if s.ace[i]) <= 1 and sum(y.values()) == 60
def build(x, D, K, s, steps=8, least=.0015):
    """Best single swap, again and again, until nothing worth `least` is left.  Only counts that at least 5% of the newest lists play; a card once added is never cut again."""
    y = dict(x); done = []; added, cut = set(), set()
    for _ in range(steps):
        r = [q for q in clinic.swaps(y, D, K, top=40) if q[0] >= least and q[2] not in added and q[3] not in cut and q[0] > .5 * q[1] and y.get(q[3], 0) + 1 <= K["hi"][q[3]] and y[q[2]] - 1 >= K["lo"][q[2]]]
        if not r: break
        v, se, c, a = r[0]; y[c] -= 1; y[a] = y.get(a, 0) + 1; y = {i: n for i, n in y.items() if n > 0}; done.append((v, se, c, a)); added.add(a); cut.add(c)
    return y, done
if __name__ == "__main__":
    t = time.time(); s = g.prepare(); P = s.P; n = len(P); G = json.load(open(os.path.join(OUT, "grader.json"))); cg, co = G["slope_general"][0], G["slope_deck"][0]; deck = P.deck_id.values; said = np.zeros(n); count = np.zeros(n); seen = np.zeros(n, bool); log = []
    for e in sorted(np.unique(s.o))[2:]:
        beta, own = g.fit(s, s.o < e, e - 1)
        for d in own:
            here = np.where((s.o == e) & (deck == d))[0]; old = np.where((s.o < e) & (deck == d))[0]
            if d == "other" or len(here) < 10 or len(old) < 60: continue
            last = max(o for o in np.unique(s.o[old]) if (s.o[old] == o).sum() >= min(20, pd.Series(s.o[old]).value_counts().max())); K, D, typ, mu = tools(s, beta, own, d, old[s.o[old] == last], cg, co); y, done = build(typ, D, K, s, steps=5); X = s.X[here].toarray()
            for v, se, c, a in done: f = np.clip(((X[:, a] - typ.get(a, 0)) - (X[:, c] - typ.get(c, 0))) / 2, -1, 1); said[here] += v * f; count[here] += f; log.append((e, d, v, se, s.cid[c], s.cid[a], float((f >= 1).mean())))
            seen[here] = True
    Z = pilot_controls(P); f = lambda v, k=1: f"{k * v[0]:+.2f} ± {k * v[1]:.2f}"; R = {"lists": int(seen.sum()), "swaps": len(log), "promised_per_swap": float(np.mean([l[2] for l in log]))}
    b, e_ = solve(*pieces(P, np.c_[said, seen, Z].astype(float))); R["slope_across"] = [b[0], e_[0]]; b, e_ = themselves(P, said * 1.); R["slope_person"] = [float(b[0]), float(e_[0])]; b, e_ = solve(*pieces(P, np.c_[count, seen, Z].astype(float))); R["swap_across"] = [b[0], e_[0]]; b, e_ = themselves(P, count * 1.); R["swap_person"] = [float(b[0]), float(e_[0])]
    print(f"advice given before the event: {len(log)} swaps, {R['lists']} lists; promised per swap {100 * R['promised_per_swap']:.2f} points"); print("came true (1 = as promised): across people", f(R["slope_across"]), "| same person", f(R["slope_person"])); print("points per swap already played: across people", f(R["swap_across"], 100), "| same person", f(R["swap_person"], 100))
    # the list it would build today
    beta, own = g.fit(s, np.ones(n, bool), s.o.max()); cur = (P.window == P.window[P.order == P.order.max()].iloc[0]).values; R["decks"] = []
    for d, m in P[cur].deck_id.value_counts().items():
        if m < 40 or d == "other" or d not in own: continue
        rows = np.where(cur & (deck == d))[0]; K, D, typ, mu = tools(s, beta, own, d, rows, cg, co); y, done = build(typ, D, K, s); R["decks"].append(dict(id=d, name=P.deck_name.iloc[rows[0]], lists=int(m), swaps=[[round(100 * v, 2), round(100 * se, 2), s.cid[c], s.cid[a], round(float(mu[c]), 1), round(float(mu[a]), 1)] for v, se, c, a in done], total=round(100 * sum(v for v, *_ in done), 1), list=[[int(k), s.cid[i], str(s.job[i])] for i, k in sorted(y.items(), key=lambda z: (s.job[z[0]], -z[1]))])); print(f"{R['decks'][-1]['name'][:26]:27s} +{R['decks'][-1]['total']:.1f}  " + "; ".join(f"-{c.split(' [')[0]} +{a.split(' [')[0]} ({v:+.1f}±{se_:.1f})" for v, se_, c, a, *_ in R["decks"][-1]["swaps"][:5]))
    save_json("builder", R); pd.DataFrame(log, columns="order deck gain se cut add already".split()).to_pickle(pk("advice")); print(round(time.time() - t, 1), "s")
