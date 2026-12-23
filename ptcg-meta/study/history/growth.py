"""How people grow: strength by number of big events played, each person against their own first event, and who comes back.
usage: STUDY_ERA=results python growth.py   (after tables.py)"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import *
t = time.time(); P = load("P1").set_index("uid"); k, y = strength(P); R = {}; P["k"] = k; P["y"] = y; Q = P.sort_values("order"); g = Q.groupby("player_id"); Q["no"] = g.cumcount(); Q["n"] = g.tid.transform("size"); Q["next_day"] = g.date.shift(-1); Q["back"] = ((Q.next_day - Q.date).dt.days <= 200); u = Q[(Q.k > 5) & (Q.date < "2026-05-20")]
R["back"] = u.groupby(pd.qcut(u.y, 5, labels=False)).back.mean().tolist(); print("comes back within 200 days, by result (worst to best fifth):", np.round(R["back"], 3)); one = u[u.no == 0]; R["back_after_first"] = one.groupby(pd.qcut(one.y, 5, labels=False)).back.mean().tolist(); print("  after a first event:", np.round(R["back_after_first"], 3))
P = P.join(Q[["no", "n"]]); no = P.no.values; n = P.n.values
for N in (6, 10, 15):
    m = (n >= N) & (no < N); bins = [(0, 0), (1, 1), (2, 3), (4, 5), (6, 9), (10, 14)]; bins = [b for b in bins if b[0] < N]; G = np.c_[tuple(((no >= a) & (no <= b) & (n >= N)).astype(float) for a, b in bins)]; rest = np.c_[(n >= N) & (no >= N), n == 2, n == 3, n == 4, (n >= 5) & (n < N)].astype(float); b, s = solve(*pieces(P, np.c_[G, rest])); print(f"people with {N}+ events, strength at their event number", {f"{a+1}-{c+1}" if a != c else str(a + 1): f"{100*x:+.1f} ± {100*z:.1f}" for (a, c), x, z in zip(bins, b, s)})
# everyone against themselves, by number of events played before; planted check for the leak from coming back after a good result
G = np.c_[no == 1, no == 2, (no >= 3) & (no <= 4), (no >= 5) & (no <= 7), (no >= 8) & (no <= 12), no > 12].astype(float); b, s = themselves(P, G); R["growth"] = [[n_, x, z, int(v)] for n_, x, z, v in zip(["2nd event", "3rd", "4th or 5th", "6th to 8th", "9th to 13th", "14th or later"], b, s, G.sum(0))]; print("same person, vs their first event: 2nd, 3rd, 4-5th, 6-8th, 9-13th, 14th+", [f"{100*x:+.1f} ± {100*z:.1f}" for x, z in zip(b, s)])
G2 = G[:, 1:]; m = (no > 0); b, s = themselves(P, np.c_[no == 0, G2].astype(float)); print("same person, vs their second event: 1st, 3rd, 4-5th, 6-8th, 9-13th, 14th+", [f"{100*x:+.1f} ± {100*z:.1f}" for x, z in zip(b, s)]); save_json("growth", R); print(round(time.time() - t, 1), "s")
