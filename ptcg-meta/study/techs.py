"""Step 6.  Tech cards: gain against the target, cost everywhere else.  Picked on half of the events, measured on the other half."""
import time
from common import *
t = time.time(); P, cid, X, job, info = lists(); X = X.tocsc(); M = load("M1"); g = pd.factorize(cells(P))[0]; n = np.bincount(g); big = n[g] >= 8; ix = pd.Series(range(len(P)), index=P.index); u = ix[M.uid].values; ev = pd.factorize(M.tid)[0]; od, ol = pd.factorize(M.opp_deck); r = (M.r - M.dsk).values; use = (M.deck != M.opp_deck).values
nm = P.drop_duplicates("deck_id").set_index("deck_id").deck_name; half = np.random.default_rng(3).permutation(ev.max() + 1)[ev] % 2; no = len(ol); s2 = np.var(r[use]); L = []
for c in np.where(np.asarray((X > 0).sum(0)).ravel() >= 250)[0]:
    v = np.asarray(X[:, [c]].todense()).ravel(); v = np.where(big, v - (np.bincount(g, v) / n)[g], 0.); x = v[u]; k = use & (x != 0)
    if (x[k] ** 2).sum() < 400: continue
    a = od[k] * 2 + half[k]; xx = np.bincount(a, x[k] ** 2, 2 * no).reshape(no, 2); xr = np.bincount(a, x[k] * r[k], 2 * no).reshape(no, 2); T = xx.sum(0); R = xr.sum(0)
    for o in range(no):
        if xx[o].min() >= 60: L.append((cid[c], nm[ol[o]], *[z for h in (0, 1) for z in (xr[o, h] / xx[o, h], s2 / xx[o, h], (R[h] - xr[o, h]) / (T[h] - xx[o, h]), s2 / (T[h] - xx[o, h]))]))
L = pd.DataFrame(L, columns=["card", "vs", "t0", "vt0", "e0", "ve0", "t1", "vt1", "e1", "ve1"])
for h in "01": L["d" + h] = L["t" + h] - L["e" + h]; L["vd" + h] = L["vt" + h] + L["ve" + h]
w = 1 / (L.vd0 + L.vd1); cov = (w * L.d0 * L.d1).sum() / w.sum(); res = []
for zc in (1.5, 2, 3):
    G = pd.concat([pd.DataFrame(dict(gain=q["t" + b], vg=q["vt" + b], cost=q["e" + b], vc=q["ve" + b], said=q["t" + a])) for a, b in ("01", "10") for q in [L[L["d" + a] / L["vd" + a] ** .5 > zc]]]); wg = 1 / (G.vg + .0002); wc = 1 / (G.vc + .00002)
    res.append(dict(z=zc, picks=len(G), promised=100 * np.average(G.said, weights=wg), target=100 * np.average(G.gain, weights=wg), target_se=100 / wg.sum() ** .5, elsewhere=100 * np.average(G.cost, weights=wc), elsewhere_se=100 / wc.sum() ** .5))
print(pd.DataFrame(res).round(2).to_string(index=False)); pool = lambda a, b: (L[a + "0"] / L[b + "0"] + L[a + "1"] / L[b + "1"]) / (1 / L[b + "0"] + 1 / L[b + "1"])
# most card x opponent effects are nil and a few are large: a mixture of spreads, weights fitted by EM, decides how much of a measured effect to believe
SD = np.array([0, .5, 1, 2, 4, 8, 16]) / 100
def believe(d, vd, w=None):
    V = SD[None, :] ** 2 + vd[:, None]; lik = np.exp(-.5 * d[:, None] ** 2 / V) / V ** .5
    if w is None:
        w = np.ones(len(SD)) / len(SD)
        for _ in range(400): r = lik * w; r /= r.sum(1, keepdims=True); w = r.mean(0)
    r = lik * w; r /= r.sum(1, keepdims=True); return (r * SD ** 2 / V).sum(1) * d, w
a = L.d0.values, L.vd0.values, L.d1.values, L.vd1.values; chk = []
for d1, v1, d2, v2 in (a, a[2:] + a[:2]):
    m, _ = believe(d1, v1); chk += list(zip(m, d2, v2))
chk = np.array(chk); fit = {}
for lo, hi in ((-1, -.02), (-.02, -.005), (-.005, .005), (.005, .02), (.02, .05), (.05, 1)):
    k = (chk[:, 0] >= lo) & (chk[:, 0] < hi)
    if k.sum() > 5: w = 1 / (chk[k, 2] + .0002); fit[f"{100*lo:g} to {100*hi:g}"] = [int(k.sum()), round(100 * np.average(chk[k, 0], weights=w), 2), round(100 * np.average(chk[k, 1], weights=w), 2), round(100 / w.sum() ** .5, 2)]
print("expected from one half of the events -> [pairs, expected, measured on the other half, se]:", fit)
L["vd"] = 1 / (1 / L.vd0 + 1 / L.vd1); L["d"] = pool("d", "vd"); L["z"] = L.d / L.vd ** .5; L["elsewhere"] = 100 * pool("e", "ve"); m, wts = believe(L.d.values, L.vd.values); print("share of pairs by size of the true effect (sd in points):", dict(zip((100 * SD).tolist(), wts.round(3)))); L["gain"] = 100 * m + L.elsewhere; L["measured"] = 100 * pool("t", "vt")
cur = P[P.window == "CUR"].deck_name.value_counts(normalize=True) * 100; L["field"] = L.vs.map(cur).fillna(0); L["breakeven"] = np.where(L.elsewhere < 0, 100 * -L.elsewhere / (L.gain - L.elsewhere), 0); B = L[(L.d0 > 0) & (L.d1 > 0) & (L.z > 3.2)].sort_values("gain", ascending=False)
cols = ["card", "vs", "measured", "gain", "elsewhere", "breakeven", "field", "z"]; print(B[cols].head(24).round(1).to_string(index=False)); L[L.z.abs() > 2][cols].round(3).to_csv(os.path.join(OUT, "techs.csv"), index=False); save_json("techs", {"test": res, "calibration": fit, "best": B[cols].head(40).to_dict("records")}); print(len(L), "card x opponent pairs;", round(time.time() - t, 1), "s")
