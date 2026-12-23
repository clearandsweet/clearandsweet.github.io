"""Decks over 27 months (results only), with the pilots taken out: how long an edge lasts, what popularity and wins do, rogue decks.
usage: STUDY_ERA=results python decks.py"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import *
t = time.time(); P = load("P1").set_index("uid"); M = load("M1"); W = load("W"); R = {}; f = lambda b, s, d=1: f"{100 * b:+.{d}f} ± {100 * s:.{d}f}"
Z = pilot_controls(P); I, S = pieces(P, Z); sk = pd.Series(Z @ np.linalg.solve(I.sum(0) + 1e-6 * np.eye(5), S.sum(0)), P.index); M["o"] = M.tid.map(P.drop_duplicates("tid").set_index("tid")["order"]); M["adj"] = M.y - .5 - (M.uid.map(sk) - M.ouid.map(sk)).values; N = M[(M.deck != M.opp_deck) & (M.deck != "other")]
day = P.drop_duplicates("tid").set_index("order").date.sort_index(); win = P.drop_duplicates("tid").set_index("order").window; form = ["SFA", "SCR", "SSP", "PRE", "JTG", "DRI", "BLK", "MEG", "PFL", "ASC", "POR", "CRI", "WORLDS", "S27", "CUR"]; fi = {w: i for i, w in enumerate(form)}; era = lambda w: 0 if fi[w] < 4 else 1 if fi[w] < 10 else 2      # rotations in April 2025 and April 2026
d = N.groupby(["o", "deck"]).agg(y=("adj", "mean"), n=("adj", "size")).reset_index(); h = P.groupby(["order", "deck_id"]).size().rename("lists").reset_index().set_axis(["o", "deck", "lists"], axis=1); h["share"] = h.lists / h.groupby("o").lists.transform("sum"); d = d.merge(h, on=["o", "deck"]); d["w"] = d.o.map(win); d["day"] = d.o.map(day)
# 1. how long an edge lasts ------------------------------------------------------------------------------------------
B = d[d.n >= 80].copy(); B["v"] = .2 / B.n; B["c"] = B.y - B.groupby("o").apply(lambda x: np.average(x.y, weights=x.n)).reindex(B.o).values; J = B.merge(B, on="deck", suffixes=("", "2")); J = J[J.o2 > J.o].copy(); J["gap"] = (J.day2 - J.day).dt.days / 7; J["wt"] = 1 / ((J.v + .0007) * (J.v2 + .0007)) ** .5; J["pr"] = J.c * J.c2; rng = np.random.default_rng(0)
def cov(x):
    if len(x) < 20: return np.nan, np.nan
    v = np.average(x.pr, weights=x.wt); u = pd.factorize(x.deck)[0]; c = np.bincount(u, x.wt * (x.pr - v)); return v, (c ** 2).sum() ** .5 / x.wt.sum()
same = J.w == J.w2; e1, e2 = J.w.map(era), J.w2.map(era); sets = J.w2.map(fi) - J.w.map(fi); groups = (("same format, up to 3 weeks apart", same & (J.gap <= 3)), ("same format, 3 to 10 weeks", same & (J.gap > 3)), ("one new set later", (sets == 1) & (e1 == e2)), ("two or more sets later, no rotation", (sets >= 2) & (e1 == e2)), ("after a rotation", e1 != e2)); R["edge"] = []
for n_, m in groups: v, s = cov(J[m]); R["edge"].append([n_, int(m.sum()), v, s])
base = R["edge"][0][2]; print("spread of deck strength (sd, points)", round(100 * base ** .5, 1)); [print(f"  {n_:38s} pairs {k:6d}  kept {100 * v / base:5.0f}% ± {100 * s / base:.0f}%") for n_, k, v, s in R["edge"]]
# 2. what last event's best deck does next ----------------------------------------------------------------------------
rows = []
for o in range(1, int(d.o.max()) + 1):
    a, b = d[(d.o == o - 1) & (d.n >= 150)], d[d.o == o].set_index("deck")
    if win[o] != win[o - 1] or len(a) < 6: continue
    a = a.assign(z=a.y - np.average(a.y, weights=a.n)).sort_values("z", ascending=False); first = P[(P.order == o - 1) & (P.placement == 1)].deck_id.iloc[0]
    for i, r in enumerate(a.itertuples()):
        if r.deck in b.index and b.n[r.deck] >= 40: rows.append((o, r.deck, i, r.z, b.y[r.deck] - np.average(b.y, weights=b.n), b.n[r.deck], r.share, b.share[r.deck], r.deck == first))
X = pd.DataFrame(rows, columns="o deck rank z next n share share2 won".split()); avg = lambda x: (np.average(x.next, weights=x.n), (.2 / x.n.sum() + .0004 / len(x)) ** .5); R["best_next"] = {k: [float(x.z.mean()), *avg(x), len(x)] for k, x in (("top 3", X[X["rank"] < 3]), ("middle", X[(X["rank"] >= 3) & (X.z > X.z.quantile(.33)) & (X.z < X.z.quantile(.67))]), ("worst 3", X[X["rank"] >= X.groupby("o")["rank"].transform("max") - 2]))}; print("last event -> next event:", {k: f"{100 * v[0]:+.1f} -> {f(v[1], v[2])}" for k, v in R["best_next"].items()})
w = X[X.won]; o_ = X[~X.won & (X["rank"] < 6)]; R["winner"] = [float(np.exp(np.log(w.share2 / w.share).mean())), float(np.exp(np.log(o_.share2 / o_.share).mean())), *avg(w), float(w.z.mean()), len(w), *avg(o_), float(o_.z.mean())]; print(f"the winner's deck: share x{R['winner'][0]:.2f} at the next event (other good decks x{R['winner'][1]:.2f}); result {100 * w.z.mean():+.1f} -> {f(*avg(w))}; other good decks {100 * o_.z.mean():+.1f} -> {f(*avg(o_))}; events {len(w)}")
# 3. popularity: when a deck's share grows or shrinks between two events of a format ------------------------------------
Y = J[same & (J.o2 - J.o <= 2)].copy(); Y["g"] = np.log(Y.share2 / Y.share); ww = 1 / (Y.v2 + .02 ** 2); A = np.c_[Y.g, Y.c, np.log(Y.share), np.ones(len(Y))]; bb = np.linalg.solve(A.T @ (A * ww.values[:, None]), A.T @ (ww * Y.c2)); boot = []
u = Y.deck.unique()
for _ in range(200): z = Y.merge(pd.DataFrame(dict(deck=rng.choice(u, len(u)))), on="deck"); q = 1 / (z.v2 + .02 ** 2); a = np.c_[z.g, z.c, np.log(z.share), np.ones(len(z))]; boot.append(np.linalg.solve(a.T @ (a * q.values[:, None]), a.T @ (q * z.c2)))
R["popularity"] = [float(bb[0] * np.log(2)), float(np.std(boot, 0)[0] * np.log(2))]; print("result when a deck's share doubles, same strength before:", f(*R["popularity"]))
# 4. rogue decks ------------------------------------------------------------------------------------------------------
d["g"] = pd.cut(d.share, [0, .002, .005, .01, .02, .05, .1, 1], labels=["under 0.2%", "0.2-0.5%", "0.5-1%", "1-2%", "2-5%", "5-10%", "over 10%"]); sh = d.set_index(["o", "deck"]).g; N = N.assign(g=sh.reindex(pd.MultiIndex.from_arrays([N.o, N.deck])).values); strong_ = strong(P); st = pd.Series(strong_, P.index); N["strong"] = N.uid.map(st).values; R["rogue"] = {}
for lab, x in (("all", N), ("strongest fifth", N[N.strong]), ("everyone else", N[~N.strong]), ("before April 2025", N[N.window.map(era) == 0]), ("April 2025 - April 2026", N[N.window.map(era) == 1]), ("since April 2026", N[N.window.map(era) == 2])): q = x.groupby("g", observed=False).adj.agg(["mean", "size"]); R["rogue"][lab] = [[str(i), float(a), float((.2 / b) ** .5), int(b)] for i, a, b in zip(q.index, q["mean"], q["size"])]; print(f"by share of the field, {lab:24s}", {i: f"{100 * a:+.1f}" for i, a, *_ in R["rogue"][lab]})
save_json("decks", R); print(round(time.time() - t, 1), "s")
