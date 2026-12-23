"""Step 3.  List grader.  For each event it is trained ONLY on earlier events, mostly on people compared with themselves, then graded against what happened.
grade = general rules (kinds of card, four-ofs, different cards, distance from the last event's average list) + this deck's own card results."""
import time, types
from common import *
OWN, V, TAU, DECAY = 8, .03, .010, .9      # V: how strongly a person's own level is removed; TAU: how large one card's effect may be; DECAY: weight kept per event of age
def prepare():
    P, cid, X, job, info = lists(); X = X.tocsr(); ace, en = flags(job, info); k, y = strength(P); ck = cells(P); cm = lambda v: v - pd.DataFrame(v).groupby(ck).transform("mean").values; J = [j for j in np.unique(job) if j != "basic_poke"]; names = J + ["different cards", "4-ofs", "1-ofs", "cards away from the usual list"]
    F0 = np.c_[tuple(np.asarray(X[:, job == j].sum(1)).ravel() for j in J) + (np.asarray((X > 0).sum(1)).ravel(), np.asarray((X == 4).sum(1)).ravel(), np.asarray((X[:, ~en & ~ace] == 1).sum(1)).ravel(), away(P, X))].astype(float); eb = P.events_before.values; past = np.c_[P.skill_before * 1.0, eb == 1, eb == 2, eb >= 3, P.oth_before > 0].astype(float); D = {}; deck = P.deck_id.values
    for d in np.unique(deck):
        ix = np.where(deck == d)[0]
        if len(ix) >= 60: n = np.asarray((X[ix] > 0).sum(0)).ravel(); c = np.where((n >= OWN) & (n <= len(ix) - OWN))[0]; x = X[ix][:, c].toarray(); D[d] = (ix, c, x - pd.DataFrame(x).groupby(ck[ix]).transform("mean").values)
    return types.SimpleNamespace(P=P, cid=cid, X=X, job=job, info=info, ace=ace, en=en, J=J, names=names, p=len(names), F0=F0, F=cm(F0), past=past, G=np.c_[cm(F0), cm(past)], k=k, y=y, D=D, who=person(P), o=P.order.values)
def fit(s, tr, now, controls=None):
    """Weights from the lists in tr, as seen just after event number `now`."""
    G = s.G if controls is None else controls; nw = s.who.max() + 1; kk = s.k * tr * DECAY ** (now - np.minimum(s.o, now)); T = np.bincount(s.who, kk, nw); phi = V * T / (1 + V * T) / np.maximum(T, 1e-9); tot = lambda z: np.bincount(s.who, kk * z, nw)
    MG = np.stack([tot(G[:, j]) for j in range(G.shape[1])], 1); prior = np.diag([1 / .02 ** 2] * s.p + [1.] * (G.shape[1] - s.p)); beta = np.linalg.solve(G.T @ (G * kk[:, None]) - MG.T @ (MG * phi[:, None]) + prior, G.T @ (kk * s.y) - MG.T @ (phi * tot(s.y))); r = s.y - G @ beta; Mr = tot(r); own = {}
    for d, (ix, c, x) in s.D.items():
        m = tr[ix]
        if m.sum() < 60: continue
        z = x[m]; w = kk[ix[m]]; u, inv = np.unique(s.who[ix[m]], return_inverse=True); M = sp.csr_matrix((w, (inv, np.arange(len(inv)))), (len(u), len(inv))) @ z; Q = np.linalg.inv(z.T @ (z * w[:, None]) - M.T @ (M * phi[u][:, None]) + np.eye(len(c)) / TAU ** 2); own[d] = (c, Q @ (z.T @ (w * r[ix[m]]) - M.T @ (phi[u] * Mr[u])), np.sqrt(np.diag(Q)))
    return beta[:s.p], own
if __name__ == "__main__":
    t = time.time(); s = prepare(); P = s.P; n = len(P); gen = np.zeros(n); own = np.zeros(n); done = np.zeros(n, bool); Z = pilot_controls(P)
    for e in sorted(np.unique(s.o))[2:]:
        beta, B = fit(s, s.o < e, e - 1); te = s.o == e; gen[te] = s.F[te] @ beta
        for d, (c, b, _) in B.items(): ix, _, x = s.D[d]; m = s.o[ix] == e; own[ix[m]] = x[m] @ b; done[ix[m]] = True
    gen, own = gen * done, own * done; q = gen + own; q = np.where(done, q - pd.Series(np.where(done, q, np.nan)).groupby(cells(P)).transform("mean").fillna(0).values, 0); g1 = np.where(done, s.who, s.who.max() + 1 + np.arange(n)); f = lambda v: f"{v[0]:+.2f} ± {v[1]:.2f}"
    R = {"graded": int(done.sum()), "people": None}; b, se = solve(*person_pieces(P, np.c_[gen, own], g1)); R["slope_general"], R["slope_deck"] = [b[0], se[0]], [b[1], se[1]]; R["slope_all"] = same_person(P, q, g1); R["people"] = R["slope_all"][2]; R["slope_same_deck"] = same_person(P, q, np.where(done, person_deck(P), g1.max() + 1 + np.arange(n))); I, S = pieces(P, np.c_[q, done, Z].astype(float)); b, se = solve(I, S); R["slope_across"] = [b[0], se[0]]
    print("lists graded before their event", R["graded"], "| what came true, same person:", f(R["slope_all"]), "| same person and deck:", f(R["slope_same_deck"]), "| across people:", f(R["slope_across"]), "| general rules", f(R["slope_general"]), "own cards", f(R["slope_deck"]))
    cut = np.quantile(q[done], [.1, .25, .4, .6, .75, .9]); c = np.digitize(q, cut); keep = [0, 1, 2, 4, 5, 6]; D = np.c_[tuple(((c == i) & done).astype(float) for i in keep)]; a = solve(*person_pieces(P, D, g1)); b = solve(*pieces(P, np.c_[D, Z])); z = lambda v: np.insert(v[:6], 3, 0); R["group"] = ["Worst tenth", "Next 15%", "Next 15%", "Middle fifth", "Next 15%", "Next 15%", "Best tenth"]; R["promised"] = [float(q[done & (c == i)].mean()) for i in range(7)]; R["real"], R["se"], R["across"], R["across_se"] = z(a[0]), z(a[1]), z(b[0]), z(b[1])
    print(pd.DataFrame({"group": R["group"], "promised": R["promised"], "same person": R["real"], "se": R["se"], "across people": R["across"], "se ": R["across_se"]}).set_index("group").mul(100).round(1).to_string()); R["spread"] = 100 * q[done].std() * R["slope_all"][0]; top = strong(P); R["by"] = {}
    for w, m in (("strongest fifth", top), ("everyone else", ~top), *((x, (P.window == x).values) for x in ("CRI", "S27", "CUR"))): b, se = solve(*pieces(P, np.c_[q * m, q * ~m, m.astype(float), Z])); R["by"][w] = [b[0], se[0]]
    print("one typical step of the grade is worth", round(R["spread"], 1), "points for the same person | across people by group:", {k: f(v) for k, v in R["by"].items()}); pd.Series(np.where(done, q, np.nan), index=P.index).to_pickle(pk("grade")); save_json("grader", R); print(round(time.time() - t, 1), "s")
