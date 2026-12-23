"""Step 1.  Study tables: results against matchup expectation, pilot strength from OTHER events, and one exact regression block per event."""
import hashlib, time
import scipy.linalg as la, scipy.sparse.linalg as sl
from scipy.optimize import minimize
from common import *
t = time.time(); txt = {"tid": str}
P = pd.read_csv(DATA + "/processed/players.csv.gz", dtype=txt); L = pd.read_csv(DATA + "/processed/list_cards.csv.gz", dtype={"tid": str, "number": str}); C = pd.read_csv(DATA + "/processed/cards.csv.gz")
W = pd.read_csv(DATA + "/out/events_windows.csv", dtype=txt); M = pd.read_csv(DATA + "/out/player_matches_long.csv.gz", dtype=txt)
L["uid"] = L.tid + ":" + L.tp_id.astype(str); L["cid"] = np.where(L["cat"] == "pokemon", L.card_key, L.name); g = L.groupby(["uid", "cid"])["count"].sum().reset_index().sort_values(["uid", "cid"])
h = (g.cid + "=" + g["count"].astype(str)).groupby(g.uid).agg("|".join).map(lambda s: hashlib.md5(s.encode()).hexdigest()[:12])          # fingerprint of the exact 60
P["uid"] = P.tid + ":" + P.tp_id.astype(str); P["h"] = P.uid.map(h); W["order"] = range(len(W)); w = W.set_index("tid"); P["window"] = P.tid.map(w.window); P["order"] = P.tid.map(w["order"]); P = P[P.has_list == 1].copy()
# matches between two players with lists; a tie counts half here
M = M[M.result.isin(["p1", "p2", "tie"])].copy(); M["uid"] = M.tid + ":" + M.player.astype(str); M["ouid"] = M.tid + ":" + M.opp.astype(str); M["y"] = M.w + .5 * M.t; M = M[M.uid.isin(P.uid) & M.ouid.isin(P.uid)]
k = M.groupby(["window", "deck", "opp_deck"]).y.agg(["sum", "size"]); k["e"] = (k["sum"] + 15) / (k["size"] + 30); M = M.join(k.e, on=["window", "deck", "opp_deck"]); M["r"] = M.y - M.e      # result minus matchup expectation
pid = P.set_index("uid").player_id; M["pid"] = M.uid.map(pid); M["opid"] = M.ouid.map(pid); one = M[M.uid < M.ouid]; ids = {x: i for i, x in enumerate(P.player_id.unique())}; n = len(ids)
def rate(d, lam=30):
    """Ridge rating of every pilot from the matches in d."""
    i = d.pid.map(ids).values; j = d.opid.map(ids).values; m = len(d); A = sp.csr_matrix((np.r_[np.ones(m), -np.ones(m)], (np.r_[range(m), range(m)], np.r_[i, j])), (m, n)); x, _ = sl.cg(A.T @ A + lam * sp.eye(n), A.T @ d.r.values, rtol=1e-6, maxiter=300); return x, np.bincount(np.r_[i, j], minlength=n)
for col, pick in (("skill", lambda e: one[one.tid != e]), ("skill_before", lambda e: one[one.tid.map(w["order"]) < w["order"][e]])):
    s = {}
    for e in sorted(P.tid.unique()): x, c = rate(pick(e)); u = P[P.tid == e]; ix = u.player_id.map(ids); s.update(zip(u.uid, zip(x[ix], c[ix])))
    P[col] = [s[u][0] for u in P.uid]; P["oth" if col == "skill" else "oth_before"] = [s[u][1] for u in P.uid]
P["events_before"] = P.sort_values("order").groupby("player_id").cumcount().reindex(P.index); sk = P.set_index("uid").skill; M["dsk"] = M.uid.map(sk) - M.ouid.map(sk)
for name, x in (("P1", P), ("M1", M), ("C", C), ("W", W), ("g", g)): x.to_pickle(pk(name))
print("lists", len(P), "matches", len(one), round(time.time() - t, 1), "s")
# one dense block per event: result - expectation = strength_i - strength_j + luck
def blocks():
    o = M[M.uid < M.ouid]
    for e, p in P.groupby("tid", sort=True):
        m = o[o.tid == e]; ix = {u: i for i, u in enumerate(p.uid)}; i = m.uid.map(ix).values; j = m.ouid.map(ix).values; n = len(p); S = np.zeros((n, n)); z = np.zeros(n)
        for a, b, v in ((i, i, 1), (j, j, 1), (i, j, -1), (j, i, -1)): np.add.at(S, (a, b), v)
        np.add.at(z, i, m.r.values); np.add.at(z, j, -m.r.values); yield e, p, S, z, len(m), float((m.r ** 2).sum())
B = list(blocks())
def nll(v):
    s2, t2 = np.exp(v); k = s2 / t2; L = 0
    for e, p, S, z, m, rr in [b for b in B if len(b[1]) < 2300][::2]: c = la.cho_factor(S + k * np.eye(len(p)), lower=True, check_finite=False); L += .5 * (m * np.log(s2) + 2 * np.log(np.diag(c[0])).sum() - len(p) * np.log(k) + (rr - z @ la.cho_solve(c, z, check_finite=False)) / s2)
    return L
s2, t2 = np.exp(minimize(nll, np.log([.186, .0085]), method="Nelder-Mead", options=dict(xatol=.02, fatol=.5, maxiter=40)).x); print("luck variance", round(s2, 4), "strength variance", round(t2, 5)); out = {}
for e, p, S, z, m, rr in B:
    n = len(p); k = s2 / t2; c = la.cho_factor(S + k * np.eye(n), lower=True, check_finite=False); K = k / s2 * la.cho_solve(c, S, check_finite=False); q = k / s2 * la.cho_solve(c, z, check_finite=False)
    f, lab = pd.factorize(p.deck_id); D = np.zeros((n, len(lab))); D[np.arange(n), f] = 1; KD = K @ D; V = np.linalg.pinv(D.T @ KD); out[e] = dict(uid=p.uid.values, K=(K - KD @ V @ KD.T).astype(np.float32), q=q - KD @ V @ (D.T @ q), deck=f)
pickle.dump(dict(s2=s2, t2=t2, ev=out), open(pk("eng"), "wb"), protocol=4); print("done", round(time.time() - t, 1), "s")
