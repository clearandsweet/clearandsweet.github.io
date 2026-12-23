"""Can you outplay a bad matchup?  Every match between two different decks: what the matchup says (from OTHER events), what the two players' records say (from OTHER events), and whether they simply add up.
usage: STUDY_ERA=results python outplay.py   (after tables.py)"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import *
t0 = time.time(); P = load("P1").set_index("uid"); M = load("M1"); Z = pilot_controls(P); I, S = pieces(P, Z); sk = pd.Series(Z @ np.linalg.solve(I.sum(0) + 1e-6 * np.eye(5), S.sum(0)), P.index); od = P.drop_duplicates("tid").set_index("tid")["order"]; M["o"] = M.tid.map(od).values; M["d"] = (M.uid.map(sk) - M.ouid.map(sk)).values; M["r_"] = M.y - .5
N = M[(M.deck != M.opp_deck) & (M.deck != "other") & (M.opp_deck != "other") & M.deck.notna() & M.opp_deck.notna()].reset_index(drop=True); ix = pd.Index(sorted(set(N.deck) | set(N.opp_deck))); n = len(ix); k = ix.get_indexer(N.deck) * n + ix.get_indexer(N.opp_deck); o = N.o.values; no = o.max() + 1; adj = (N.r_ - N.d).values
# matchup from events within 6 of this one, never this one, so it is close in time but shares no luck; shrunk towards the difference of the two decks
from scipy.sparse import csr_matrix
A = csr_matrix((adj, (k, o)), (n * n, no)); C = csr_matrix((np.ones(len(k)), (k, o)), (n * n, no)); near = np.array([[(.75 ** abs(a - b)) if 0 < abs(a - b) <= 6 else 0 for b in range(no)] for a in range(no)]); a_, c_ = np.asarray((A @ near)), np.asarray((C @ near)); da = a_.reshape(n, n, no).sum(1); dc = c_.reshape(n, n, no).sum(1); dm = da / (dc + 80); i, j = k // n, k % n; m = (a_[k, o] + 30 * (dm[i, o] - dm[j, o])) / (c_[k, o] + 30); N["m"] = m; N["c"] = c_[k, o]; R = {}
use = (N.c >= 25).values & (N.uid < N.ouid).values; q = N[use]; ev = q.o.values; y, d, mu = q.r_.values, q.d.values, q.m.values      # each match once
def ols(F, y=y, ev=ev):
    F = np.asarray(F, float); Is = np.array([F[ev == e].T @ F[ev == e] for e in np.unique(ev)]); Ss = np.array([F[ev == e].T @ y[ev == e] for e in np.unique(ev)]); return solve(Is, Ss)
b, s = ols(np.c_[mu, d]); print(f"matches {len(q):,}: a matchup point comes true as {b[0]:.2f} ± {s[0]:.2f}, a point of player strength as {b[1]:.2f} ± {s[1]:.2f}"); R["base"] = [[b[0], s[0]], [b[1], s[1]]]; R["matches"] = int(len(q))
# does the better player's edge shrink when the pairing is lopsided?
lop = np.abs(b[0] * mu); cut = [0, .02, .05, .08, .5]; lab = ["Even (within 2 points)", "2 to 5 points", "5 to 8 points", "Over 8 points"]; g = np.digitize(lop, cut[1:-1]); F = np.c_[mu, np.stack([d * (g == i) for i in range(4)], 1)]; b2, s2 = ols(F); R["edge_by_pairing"] = [[l, b2[i + 1], s2[i + 1], int((g == i).sum())] for i, l in enumerate(lab)]; print("a point of strength is worth, by how lopsided the pairing is:", [(l, round(x, 2), round(z, 2), c) for l, x, z, c in R["edge_by_pairing"]])
# and is it different for the better player being the favourite or the underdog?
fav = np.sign(d) * b[0] * mu; hi = fav > .05; lo = fav < -.05; b3, s3 = ols(np.c_[mu, d * hi, d * lo, d * ~(hi | lo)]); R["favourite"] = [[l, b3[i + 1], s3[i + 1]] for i, l in enumerate(["better player has the good side", "better player has the bad side", "even"])]; print("  better player on the good side / bad side / even pairing:", [(round(x, 2), round(z, 2)) for _, x, z in R["favourite"]])
# plain numbers: win rate (ties half) of the better player by gap in strength and side
gap = np.abs(d); sg = np.sign(d); yy = sg * y; G = np.digitize(gap, [.04, .08, .12, .16]); side = np.digitize(fav, [-.08, -.03, .03, .08]); tab = pd.DataFrame(dict(gap=G, side=side, y=yy)).groupby(["gap", "side"]).y.agg(["mean", "size"]); R["table"] = [[int(a), int(c), float(r["mean"]), int(r["size"])] for (a, c), r in tab.iterrows()]; print((100 * tab["mean"].unstack() + 50).round(1).to_string()); print(tab["size"].unstack().to_string()); print("typical gap in strength between two players:", round(100 * float(np.median(gap)), 1), "points; typical lopsidedness of a pairing:", round(100 * float(np.median(lop)), 1), "points")
save_json("outplay", R); print(round(time.time() - t0, 1), "s")
