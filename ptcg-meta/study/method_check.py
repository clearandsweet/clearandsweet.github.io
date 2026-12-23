"""Is 'each person compared with themselves' fair?  Plant a known effect (1.00) in the real matches, make better pilots build differently, and see what comes back."""
from common import *
P, cid, X, job, info = lists(); X = X.tocsr(); w = person(P); k, _ = strength(P); E = engine()["ev"]; pos = pd.Series(range(len(P)), index=P.index); IX = [pos[b["uid"]].values for b in E.values()]; ck = cells(P); T = np.maximum(np.bincount(w, k), 1e-12); n = np.bincount(w, k > 0)[w]; other = np.random.default_rng(0).standard_normal(w.max() + 1)[w] * .06; R = {}
for name, v in (("four-ofs", np.asarray((X == 4).sum(1)).ravel()), ("different cards", np.asarray((X > 0).sum(1)).ravel()), ("Pokémon search", np.asarray(X[:, job == "find_pokemon"].sum(1)).ravel()), ("distance", away(P, X))):
    v = v.astype(float); c = v - pd.Series(v).groupby(ck).transform("mean").values; habit = (np.bincount(w, k * c) / T)[w]; first = np.zeros(w.max() + 1); o = np.argsort(-P.order.values, kind="stable"); first[w[o]] = c[o]; first = first[w]
    for story, p in (("better pilots build differently", habit / habit[n > 1].std() * .05), ("better pilots built differently at first", first / first[n > 1].std() * .05), ("better pilots come more often", np.log(n.clip(1)) * .06)):
        s = .01 * v + p + other; keep = [b["q"] for b in E.values()]
        for b, ix in zip(E.values(), IX): b["q"] = b["K"] @ s[ix]
        back, raw = solve(*person_pieces(P, v))[0][0], solve(*pieces(P, v[:, None]))[0][0]
        for b, z in zip(E.values(), keep): b["q"] = z
        R[f"{name}: {story}"] = [raw * 100, back * 100]; print(f"{name:16s} {story:42s} all people together {100*raw:5.2f}   each compared with themselves {100*back:5.2f}   (planted 1.00)", flush=True)
save_json("method", R)
