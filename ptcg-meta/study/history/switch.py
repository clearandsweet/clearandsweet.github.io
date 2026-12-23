"""Switch or stay?  Predicts every deck's result against the field before each event with the same formula as the prediction ledger, checks how often a predicted
lead comes true, and then tests the advice itself on people who had to make the choice.
usage: STUDY_ERA=results python switch.py   (after people.py)"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import *
from scipy.stats import norm
t0 = time.time(); P = load("P1").set_index("uid"); M = load("M1"); Z = pilot_controls(P); I, S = pieces(P, Z); sk = pd.Series(Z @ np.linalg.solve(I.sum(0) + 1e-6 * np.eye(5), S.sum(0)), P.index); od = P.drop_duplicates("tid").set_index("tid")["order"]; M["o"] = M.tid.map(od); M["adj"] = M.y - .5 - (M.uid.map(sk) - M.ouid.map(sk)).values
N = M[M.deck != M.opp_deck]; win = P.drop_duplicates("order").set_index("order").window.sort_index(); ix = pd.Index(sorted(set(N.deck) | set(N.opp_deck))); n = len(ix); a, b = ix.get_indexer(N.deck), ix.get_indexer(N.opp_deck); o = N.o.values; E = {}; W = {}; Y = {}; C = {}; field = {}
share = np.stack([np.bincount(ix.get_indexer(P.deck_id[P.order == e].dropna()).clip(0), minlength=n) for e in win.index]).astype(float); pos = {e: i for i, e in enumerate(win.index)}
for e in win.index:
    k = o == e; Y[e] = np.bincount(a[k], N.adj.values[k], n) / np.maximum(np.bincount(a[k], minlength=n), 1); C[e] = np.bincount(a[k], minlength=n)
    k = o < e; w = .6 ** (e - 1 - o[k])
    if not k.any(): continue
    s, m = (np.bincount(a[k] * n + b[k], v, n * n).reshape(n, n) for v in (N.adj.values[k] * w, w)); dm = s.sum(1) / (m.sum(1) + 80); i = pos[e]; fw = (share[:i] * (.6 ** np.arange(i - 1, -1, -1))[:, None]).sum(0); fw[ix == "other"] = 0; mm = (s + 30 * (dm[:, None] - dm[None])) / (m + 30); f = np.where(np.eye(n) > 0, 0, fw); E[e] = (mm * f).sum(1) / np.maximum(f.sum(1), 1e-9); W[e] = m.sum(1)
rows = [(e, ix[j], E[e][j], W[e][j], Y[e][j], C[e][j], win[e] == win[win.index[pos[e] - 1]]) for e in E if pos[e] >= 2 for j in np.where((W[e] >= 40) & (C[e] >= 60) & (ix != "other"))[0]]; T = pd.DataFrame(rows, columns="o deck hat known y n same".split()); T["v"] = .22 / T.n; R = {}
def look(x, lab):
    w = 1 / (x.v + .0006); c = lambda v: v - (v * w).groupby(x.o).transform("sum") / w.groupby(x.o).transform("sum"); h, y = c(x.hat), c(x.y); s = (w * h * y).sum() / (w * h * h).sum(); miss = max((w * ((y - s * h) ** 2 - x.v)).sum() / w.sum(), 0) ** .5; j = [(w * h * y)[x.o != e].sum() / (w * h * h)[x.o != e].sum() for e in x.o.unique()]; se = np.sqrt((len(j) - 1) / len(j) * ((np.array(j) - np.mean(j)) ** 2).sum())
    R[lab] = dict(slope=s, se=se, miss=miss, n=len(x)); print(f"{lab:34s} decks x events {len(x):5d}  a predicted point comes true as {s:.2f} ± {se:.2f}, typical miss {100 * miss:.1f} points")
look(T[T.same], "same format"); look(T[~T.same], "first event of a new format")
for lab, lo, hi in (("same format, under 250 matches", 0, 250), ("same format, 250 to 1,000", 250, 1000), ("same format, over 1,000", 1000, 1e9)): look(T[T.same & T.known.between(lo, hi, inclusive="left")], lab)
# the advice itself: people whose last deck was A, at the same later event, who stayed with it or moved to B (new to them, or one they had taken to an event before)
L = N.groupby("uid").agg(y=("adj", "mean"), m=("adj", "size")); Q = P[P.deck_id.notna()].sort_values(["player_id", "order"]); g = Q.groupby("player_id"); Q["A"], Q["b4"] = g.deck_id.shift(), g.cumcount(); Q["seen"] = Q.groupby(["player_id", "deck_id"]).cumcount(); k_, y_ = strength(P); own = pd.DataFrame(dict(k=k_, y=y_), index=P.index).reindex(Q.index); Q["ly"] = (own.y * own.k.clip(0)).groupby(Q.player_id).shift(); Q = Q.join(L, how="inner")
Q = Q[Q.A.notna() & (Q.A != "other") & (Q.deck_id != "other") & Q["order"].isin(E)]; j1, j2 = ix.get_indexer(Q.deck_id), ix.get_indexer(Q.A); eo = Q["order"].values; ok = np.array([W[e][x] >= 40 and W[e][y] >= 40 for e, x, y in zip(eo, j1, j2)]); Q["gain"] = [E[e][x] - E[e][y] for e, x, y in zip(eo, j1, j2)]; Q = Q[ok]; mv = (Q.deck_id != Q.A).values; b4 = Q.b4.values
past = np.c_[Q.skill_before, Q.skill, Q.ly.fillna(0), b4 == 1, b4 == 2, b4 == 3, (b4 >= 4) & (b4 <= 6), (b4 >= 7) & (b4 <= 10), b4 > 10].astype(float); w = Q.m.values * 1.; gi = pd.factorize(Q["order"].astype(str) + Q.A)[0]; tw = np.bincount(gi, w); ev = Q["order"].values; dm = lambda F: F - np.stack([np.bincount(gi, F[:, i] * w) / tw for i in range(F.shape[1])], 1)[gi]
def within(F):      # same last deck, same event, same record
    p = F.shape[1]; F = dm(np.c_[F, past].astype(float)); y = dm(Q.y.values[:, None])[:, 0]; I, S = zip(*[((F[ev == e].T * w[ev == e]) @ F[ev == e], (F[ev == e].T * w[ev == e]) @ y[ev == e]) for e in np.unique(ev)]); b, s = solve(np.array(I), np.array(S)); return b[:p], s[:p]
f = lambda b, s: f"{100 * b:+.2f} ± {100 * s:.2f}"; new, back = mv & (Q.seen.values == 0), mv & (Q.seen.values > 0); b, s = within(np.c_[new, back, Q.gain.values * mv]); R["advice"] = dict(new=[b[0], s[0]], back=[b[1], s[1]], gain=[b[2], s[2]], people=int(len(Q)), moved=int(mv.sum())); print(f"\npeople with an earlier deck {len(Q):,}, moved {int(mv.sum()):,}.  Moving to a new deck: {f(b[0], s[0])}, back to an older one: {f(b[1], s[1])}; each predicted point of gain came true as {b[2]:+.2f} ± {s[2]:.2f}")
nm = ["3+ worse", "1 to 3 worse", "about equal", "1 to 3 better", "3+ better"]; cut = np.digitize(Q.gain.values, [-.03, -.01, .01, .03]); b, s = within(np.stack([mv & (cut == i) for i in range(5)], 1)); R["moves"] = [[n, b[i], s[i], int((mv & (cut == i)).sum())] for i, n in enumerate(nm)]; print("  moved to a deck predicted to be ...:", {n: f(x, y) for n, x, y, _ in R["moves"]}, [r[3] for r in R["moves"]])
save_json("switch", R); print(round(time.time() - t0, 1), "s")
