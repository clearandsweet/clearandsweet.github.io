"""Step 5.  What decides a match?  Splits the spread of results into pairing, pilot, deck, exact 60 and luck."""
import time
import scipy.sparse.linalg as sl
from scipy.optimize import minimize
from common import *
t = time.time(); G = engine(); s2, t2 = G["s2"], G["t2"]; P = load("P1").set_index("uid"); A = pd.concat([pd.DataFrame(dict(q=b["q"], k=np.diag(b["K"])), index=b["uid"]) for b in G["ev"].values()]); A = A[A.k > 1e-3].copy(); p = P.reindex(A.index)
A["y"] = A.q / A.k; nv = np.maximum(1 / A.k - t2, .004).values; nev = P.groupby("player_id").tid.nunique().reindex(p.player_id).values; pc = p.player_id.astype(str).values; dc = p.deck_id.astype(str).values; le = (p.tid + ":" + p.h.astype(str)).values
tot = A.groupby(pc)[["q", "k"]].sum().reindex(pc); oq = pd.Series(tot.q.values - A.q.values); ok = pd.Series(tot.k.values - A.k.values); mq = oq.groupby(le).transform("sum") - oq; mk = ok.groupby(le).transform("sum") - ok; shared = A.groupby(le).y.transform("size").values > 1      # strength of the other pilots on the same 60, from their other events
X = np.c_[np.ones(len(A)), nev == 2, nev == 3, nev == 4, nev >= 5, mq / (mk + 60), shared].astype(float); y = A.y.values
def Z(c): i, l = pd.factorize(c); return sp.csr_matrix((np.ones(len(i)), (np.arange(len(i)), i)), (len(i), len(l)))
Zs = [Z(pc), Z(np.char.add(np.char.add(pc.astype(str), ":"), dc.astype(str))), Z(le)]
def fit(th, full=False):
    v = np.exp(th); D = 1 / (v[-1] + nv); U = sp.hstack([Zs[i] * np.sqrt(v[i]) for i in range(3)]).tocsc(); H = (U.T @ U.multiply(D[:, None]).tocsc() + sp.identity(U.shape[1])).tocsc(); lu = sl.splu(H, permc_spec="MMD_AT_PLUS_A", options=dict(SymmetricMode=True), diag_pivot_thresh=0)
    ld = np.log(np.abs(lu.U.diagonal())).sum() - np.log(D).sum(); S = lambda b: D[:, None] * b - D[:, None] * (U @ lu.solve(U.T @ (D[:, None] * b))); V = S(X); I = X.T @ V; b = np.linalg.solve(I, V.T @ y); r = y - X @ b
    return (b, np.sqrt(np.diag(np.linalg.inv(I))), v) if full else .5 * (ld + r @ S(r[:, None])[:, 0])
f = minimize(fit, np.log([.0059, .00005, .0005, .002]), method="Nelder-Mead", options=dict(xatol=.05, fatol=.3, maxiter=90)); b, se, v = fit(f.x, True); sd = 100 * v ** .5
print("pilot %.1f | pilot x deck %.1f | exact 60 %.1f | rest at the event %.1f (points per sd)" % tuple(sd)); print("experience: 2, 3, 4, 5+ events vs one", (100 * b[1:5]).round(1), "±", (100 * se[1:5]).round(1), round(time.time() - t, 1), "s")
M = load("M1"); M["pair"] = np.where(M.uid < M.ouid, M.uid + M.ouid, M.ouid + M.uid); rng = np.random.default_rng(1); D = []; Q = []; N = M[M.deck != M.opp_deck].copy(); u, code = np.unique(N.pair.values.astype(str), return_inverse=True); size = P.groupby(["window", "deck_id"]).size()
for _ in range(12):      # two random halves of the matches: only what repeats is real
    N["h"] = (rng.random(len(u)) < .5)[code]; a = N.groupby(["window", "deck", "h"]).y.mean().unstack().dropna(); w = size.reindex(pd.MultiIndex.from_tuples(a.index)).fillna(0).values; c = lambda x, z: np.average((x - np.average(x, weights=w)) * (z - np.average(z, weights=w)), weights=w); D.append(c(a[True], a[False]))
    e = N.groupby(["window", "deck", "opp_deck", "h"]).y.agg(["mean", "size"]).unstack().dropna(); i = e.index.to_frame(index=False); k1 = pd.MultiIndex.from_frame(i[["window", "deck"]]); k2 = pd.MultiIndex.from_frame(i[["window", "opp_deck"]]); w2 = e["size"].sum(axis=1).values; r = [e["mean"][s].values - (a[s].reindex(k1).values - a[s].reindex(k2).values + .5) for s in (True, False)]; o = np.isfinite(r[0] + r[1]); Q.append(np.average(r[0][o] * r[1][o], weights=w2[o]))
R = {"pilot": sd[0], "pilot x deck": sd[1], "exact 60": sd[2], "rest": sd[3], "deck": 100 * max(np.mean(D), 0) ** .5, "pairing": 100 * np.mean(Q) ** .5, "experience": [100 * b[1:5], 100 * se[1:5]], "result_sd": 100 * M.y.std(), "ties": M.t.mean()}; print("deck choice %.1f | pairing beyond deck averages %.1f | one result %.1f" % (R["deck"], R["pairing"], R["result_sd"])); save_json("spread", R); print(round(time.time() - t, 1), "s")
