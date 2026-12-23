"""Step 2.  What makes a list good: jobs, copies, distance from the typical list, whose list to copy, line thickness."""
import time
from common import *
t = time.time(); P, cid, X, job, info = lists(); X = X.tocsr(); Z = pilot_controls(P); ace, en = flags(job, info); top = strong(P); gk = cells(P); R = {}
cnt = lambda m: np.asarray(X[:, m].sum(1)).ravel(); J = [j for j in np.unique(job) if j != "other_trainer"]; G = np.c_[tuple(cnt(job == j) for j in J)]; w = G.mean(0) / 60; F = G - G.mean(0); p = len(J)
# --- one more card of each job -----------------------------------------------------------------------------------
def jobs(mask=None):
    if mask is None: I, S = pieces(P, np.c_[F, Z]); return relative(I, S, w)
    m = mask[:, None].astype(float); I, S = pieces(P, np.c_[F * m, m, F * (1 - m), Z]); return relative(I, S, w)
st2 = pd.Series(G[:, J.index("stage2")]).groupby(P.deck_id.values).transform("mean").values >= 1.5; st1 = ~st2 & (pd.Series(G[:, J.index("stage1")]).groupby(P.deck_id.values).transform("mean").values >= 2.5); W = P.window.values
sub = {"all": None, "strong pilots": top, "Perfect Order": W == "POR", "Chaos Rising": W == "CRI", "Sept-Nov 2026": W == "S27", "Delta Reign": W == "CUR", "Stage 2 decks": st2, "Stage 1 decks": st1, "Basic decks": ~st2 & ~st1}
R["jobs"] = {"jobs": J, "average": G.mean(0), "effect": {k: dict(zip(("b", "se"), jobs(m))) for k, m in sub.items()}}; R["jobs"]["effect"]["same person"] = dict(zip(("b", "se"), relative(*person_pieces(P, F), w)))
print(pd.DataFrame({k: 100 * v["b"] for k, v in R["jobs"]["effect"].items()}, index=J).round(1).sort_values("all").to_string())
# --- 1st, 2nd, 3rd, 4th copy ------------------------------------------------------------------------------------
def copies(sel, mask=None, own=False):
    Y = X[:, sel]; N = np.c_[tuple(np.asarray((Y >= k).sum(1)).ravel() for k in (1, 2, 3, 4))].astype(float); f = np.c_[N, 60 - np.asarray(Y.sum(1)).ravel()]; f = f - f.mean(0); u = np.r_[N.mean(0), 0]; u = u / u.sum()
    if own: return relative(*person_pieces(P, f), u)
    if mask is None: I, S = pieces(P, np.c_[f, Z]); return relative(I, S, u)
    m = mask[:, None].astype(float); I, S = pieces(P, np.c_[f * m, f * (1 - m), m, Z]); return relative(I, S, u, extra=[5])
tr = np.isin(job, ["basic_poke", "stage1", "stage2"], invert=True) & ~en & ~ace; R["copies"] = {k: dict(zip(("b", "se"), v)) for k, v in {"all": copies(~en & ~ace), "strong pilots": copies(~en & ~ace, top), "Trainers": copies(tr), "Pokémon": copies(~tr & ~en & ~ace), "same person": copies(~en & ~ace, own=True), "same person, Trainers": copies(tr, own=True), "same person, Pokémon": copies(~tr & ~en & ~ace, own=True)}.items()}; print({k: (100 * v["b"][:4]).round(2) for k, v in R["copies"].items()})
# --- list shape: more 4-ofs, more different cards; by pilot; within the same pilot -------------------------------
four = np.asarray((X == 4).sum(1)).ravel().astype(float); diff = np.asarray((X > 0).sum(1)).ravel().astype(float); R["shape"] = {}
for n, v in (("one more 4-of", four), ("one more different card", diff)):
    a = [q[0] for q in solve(*pieces(P, np.c_[v, Z]))]; b = [q[0] for q in solve(*pieces(P, np.c_[v * top, v * ~top, top.astype(float), Z]))]; R["shape"][n] = {"all": a, "strong pilots": b, "same person": same_person(P, v, person(P)), "same person, same deck": same_person(P, v, person_deck(P))}
print({k: {a: (float(round(100 * b[0], 2)), float(round(100 * b[1], 2))) for a, b in v.items()} for k, v in R["shape"].items()})
# --- distance from the deck's typical list -----------------------------------------------------------------------
gi, gl = pd.factorize(gk); d = np.full(len(P), np.nan)
for a in range(len(gl)):
    ix = np.where(gi == a)[0]
    if len(ix) >= 10: x = X[ix].toarray(); s = x.sum(0); d[ix] = np.abs(x - (s - x) / (len(ix) - 1)).sum(1) / 2
ok = np.isfinite(d); rel = np.where(ok, d - P.assign(d=d).groupby(gk).d.transform("mean").values, 0); cut = [-99, -2, -1, -.33, .33, 1, 2, 3, 5, 99]; c = np.digitize(rel, cut[1:-1]); D = np.c_[tuple(((c == i) & ok).astype(float) for i in range(9))]; keep = [i for i in range(9) if i != 3]
b, s = solve(*pieces(P, np.c_[D[:, keep], Z])); R["distance"] = {"cut": cut, "keep": keep, "b": b[:8], "se": s[:8], "n": D.sum(0), "median": float(np.nanmedian(d))}; b2, s2 = themselves(P, D[:, keep]); R["distance"]["same_b"], R["distance"]["same_se"] = b2, s2; R["distance"]["same_per_card"] = same_person(P, rel, person(P)); mid = (P.oth.values > 0) & ~top; new = P.oth.values == 0
b, s = solve(*pieces(P, np.c_[rel * top, rel * mid, rel * new, top, mid, Z])); R["distance"]["per_card"] = {"strongest fifth": [b[0], s[0]], "other pilots with a record": [b[1], s[1]], "first-timers": [b[2], s[2]]}; print("distance", (100 * R["distance"]["b"]).round(1), {k: (round(100 * v[0], 2), round(100 * v[1], 2)) for k, v in R["distance"]["per_card"].items()}, "same person per card", (100 * np.array(R["distance"]["same_per_card"][:2])).round(2), (100 * R["distance"]["same_b"]).round(1), (100 * R["distance"]["same_se"]).round(1))
sm = P.groupby([P.tid, P.h]).h.transform("size").values; b, s = solve(*pieces(P, np.c_[(sm >= 2) & (sm <= 3), (sm >= 4) & (sm <= 9), sm >= 10, rel, Z].astype(float))); R["shared60"] = {"b": b[:3], "se": s[:3], "share": float((sm > 1).mean()), "same_person": same_person(P, (sm > 1) * 1., person(P))}
# --- the main Stage 2 line --------------------------------------------------------------------------------------
Xc = X.tocsc(); C = load("C").drop_duplicates("card_key").set_index("card_key").evolves_from; nm = info["name"]; col = lambda names: np.asarray(Xc[:, [i for i, c in enumerate(cid) if nm[c] in names]].sum(1)).ravel(); s2 = [c for c, r in zip(cid, job) if r == "stage2"]; s1 = [c for c, r in zip(cid, job) if r == "stage1"]; Ln = np.zeros((len(P), 3)); on = np.zeros(len(P), bool)
for dk in P.deck_id.value_counts().index:
    m = (P.deck_id == dk).values
    if m.sum() < 150 or dk == "other": continue
    y = np.asarray(X[m].sum(0)).ravel() / m.sum(); fam = {}
    for c in s2: fam[nm[c]] = fam.get(nm[c], 0) + y[cid.get_loc(c)]
    k = max(fam, key=fam.get); pre = [C.get(c) for c in s2 if nm[c] == k][0]; bas = [C.get(c) for c in s1 if nm[c] == pre]
    if fam[k] >= 1.6 and bas: Ln[m] = np.c_[col({bas[0]}), col({pre}), col({k})][m]; on |= m
R["line"] = {}
for j, (n, ref) in enumerate((("Basic", 4), ("Stage 1", 4), ("Stage 2", 3))):
    v = Ln[:, j]; ks = [k for k in (2, 3, 4) if k != ref]; b, s = solve(*pieces(P, np.c_[tuple(((v == k) & on).astype(float) for k in ks) + ((((v < 2) | (v > 4)) & on).astype(float), Z)])); R["line"][n] = {"ref": ref, "k": ks, "b": b[:2], "se": s[:2], "n": [int(((v == k) & on).sum()) for k in ks]}; b, s = solve(*person_pieces(P, np.c_[tuple(((v == k) & on).astype(float) for k in ks) + ((((v < 2) | (v > 4)) & on).astype(float),)])); R["line"][n]["same_b"], R["line"][n]["same_se"] = b[:2], s[:2]
print("line", {k: (v["k"], (100 * v["b"]).round(1), (100 * v["se"]).round(1), "same person", (100 * v["same_b"]).round(1), (100 * v["same_se"]).round(1)) for k, v in R["line"].items()}); # two ways this could still fool us: better people keep better lists (then the NEXT list would explain today's result too), and people change lists after bad luck
o = P.order.values; w = person(P); r = np.lexsort((o, w)); e1, e2 = r[:-1], r[1:]; ok = w[e1] == w[e2]; nxt = np.full(len(P), -1); prv = nxt.copy(); nxt[e1[ok]] = e2[ok]; prv[e2[ok]] = e1[ok]; k, y = strength(P); R["checks"] = {}
for n, v in (("one more 4-of", np.asarray((X == 4).sum(1)).ravel()), ("one more different card", np.asarray((X > 0).sum(1)).ravel()), ("one card further away", away(P, X))):
    c = pd.Series(v.astype(float)); c = (c - c.groupby(cells(P)).transform("mean")).values; b, se = solve(*pieces(P, np.c_[c, np.where(nxt >= 0, c[nxt], 0), nxt >= 0, np.where(prv >= 0, c[prv], 0), prv >= 0, pilot_controls(P)].astype(float))); i = np.where((nxt >= 0) & (k > 0))[0]; D = np.c_[y[i], c[i], P.skill.values[i], np.ones(len(i))]; W = np.minimum(k[i], np.quantile(k, .9)); V = np.linalg.inv(D.T @ (D * W[:, None])); g = V @ (D.T @ (W * c[nxt[i]])); u = c[nxt[i]] - D @ g
    R["checks"][n] = {"now": [b[0], se[0]], "next": [b[1], se[1]], "previous": [b[3], se[3]], "change per 10 points": [g[0] / 10, (V @ (D.T @ (D * (W * u)[:, None] ** 2)) @ V)[0, 0] ** .5 / 10]}
print({n: {a: (round(100 * x[0], 2), round(100 * x[1], 2)) if a != "change per 10 points" else (round(x[0], 4), round(x[1], 4)) for a, x in v.items()} for n, v in R["checks"].items()})
save_json("lists", R); print(round(time.time() - t, 1), "s")
