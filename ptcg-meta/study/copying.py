"""Step 4.  Whose list should you copy?  Every adviser uses only events before the one it is judged on.  Also Japan's winning lists."""
import time
from common import *
t = time.time(); P, cid, X, job, info = lists(); X = X.tocsr(); Z = pilot_controls(P); o = P.order.values; deck = P.deck_id.values; evs = sorted(np.unique(o)); place = P.placement.values.astype(float); day2 = P.day2.fillna(0).values; E = engine()["ev"]
qk = pd.concat([pd.DataFrame(dict(q=b["q"], k=np.diag(b["K"])), index=b["uid"]) for b in E.values()]).reindex(P.index); q = qk.q.fillna(0).values; k = qk.k.fillna(0).values; pid = pd.factorize(P.player_id)[0]
names = ["last event's best finisher", "last event's top 8 with the deck", "last event's Day 2 lists", "last event's strongest pilots", "last event's average list", "where the deck is trending", "card results from every earlier event"]; adv = {n: np.zeros(len(P)) for n in names + ["Japan"]}; used = np.zeros(len(P), bool); jp = np.zeros(len(P), bool)
Jl = pd.read_csv(DATA + "/processed/jp_lists.csv.gz"); Jc = pd.read_csv(DATA + "/processed/jp_list_cards.csv.gz"); Jl["date"] = pd.to_datetime(Jl.date); Jc["cid"] = np.where(Jc["cat"] == "pokemon", Jc.card_key, Jc.name); Jc = Jc[Jc.cid.isin(cid)].groupby(["uid", "cid"])["count"].sum().reset_index(); ju = pd.Index(Jl.uid); Y = sp.csr_matrix((Jc["count"].astype(float), (ju.get_indexer(Jc.uid), cid.get_indexer(Jc.cid))), (len(ju), len(cid))); full = np.asarray(Y.sum(1)).ravel() >= 52
W = load("W"); when = pd.to_datetime(W.date.str.extract(r"^(\w+ \d+)")[0] + ", " + W.date.str[-4:]).values; stat = {}
for e in evs:
    gone = o < e; m = ((Jl.date < when[e] - np.timedelta64(2, "D")) & (Jl.date > when[e] - np.timedelta64(45, "D"))).values & full; Yj = Y[m].toarray() if m.sum() >= 100 else None
    if gone.any(): sk = np.bincount(pid[gone], q[gone], pid.max() + 1) / (np.bincount(pid[gone], k[gone], pid.max() + 1) + 60)
    for d in np.unique(deck[o == e]):
        now = np.where((o == e) & (deck == d))[0]; x = X[now].toarray(); ck = np.where(x.any(0) | (np.asarray((X[deck == d] > 0).sum(0)).ravel() > 0))[0]; x = x[:, ck]; mu = x.mean(0); n_prev = [z for z in evs if z < e and ((o == z) & (deck == d)).sum() >= 20]
        if len(now) >= 10 and n_prev:
            L = np.where((o == n_prev[-1]) & (deck == d))[0]; y = X[L][:, ck].toarray(); m0 = y.mean(0); h = np.argsort(place[L]); z = day2[L] > 0; dirs = {names[0]: y[h[0]] - m0, names[1]: y[h[:8]].mean(0) - m0, names[3]: y[np.argsort(-sk[pid[L]])[:max(5, len(L) // 5)]].mean(0) - m0}
            if z.sum() >= 3: dirs[names[2]] = y[z].mean(0) - m0
            if len(n_prev) > 1: dirs[names[5]] = m0 - X[np.where((o == n_prev[-2]) & (deck == d))[0]][:, ck].toarray().mean(0)
            v, c = stat[d]; ix = np.searchsorted(v["ck"], ck) if False else None; dirs[names[6]] = np.array([v.get(a, 0.) for a in ck]) / (np.array([c.get(a, 0.) for a in ck]) + 1 / .01 ** 2)
            used[now] = True; adv[names[4]][now] = -np.abs(x - m0).sum(1) / 2
            for n, dv in dirs.items():
                r = np.abs(dv).sum() / 2
                if r > 1e-6: adv[n][now] = (x - mu) @ dv / r
            if Yj is not None:
                f = np.zeros(X.shape[1]); f[ck] = m0; near = (60 - np.abs(Yj - f).sum(1) / 2) >= 38
                if near.sum() >= 8: dv = (Yj[near].mean(0) - f)[ck]; adv["Japan"][now] = (x - mu) @ dv / (np.abs(dv).sum() / 2); jp[now] = True
        c0 = x - mu; v, c = stat.setdefault(d, ({}, {})); num = c0.T @ q[now]; den = (k[now][:, None] * c0 * c0).sum(0)
        for a, b1, b2 in zip(ck, num, den): v[a] = v.get(a, 0.) + b1; c[a] = c.get(a, 0.) + b2
sd = lambda v, m: np.where(m, v / v[m].std(), 0); A = {n: sd(adv[n], used) for n in names}; R = {"lists": int(used.sum()), "names": names, "alone": [], "beyond_average": []}
for n in names:
    b, s = solve(*pieces(P, np.c_[A[n], Z])); R["alone"].append([b[0], s[0]])
    if n != names[4]: b, s = solve(*pieces(P, np.c_[A[n], A[names[4]], Z])); R["beyond_average"].append([b[0], s[0]])
    else: R["beyond_average"].append(None)
b, s = solve(*pieces(P, np.c_[np.c_[tuple(A[n] for n in names)], Z])); R["together"] = [[x, y] for x, y in zip(b[:7], s[:7])]; R["same_alone"] = [list(same_person(P, A[n], np.where(used, person(P), len(P) + np.arange(len(P))))[:2]) for n in names]; b, s = themselves(P, np.c_[tuple(A[n] for n in names)], np.where(used, person(P), len(P) + np.arange(len(P)))); R["same_together"] = [[x, y] for x, y in zip(b, s)]; j = sd(adv["Japan"], jp); a4 = sd(adv[names[4]], jp); b, s = solve(*pieces(P, np.c_[j, a4, Z])); R["japan"] = {"beyond_average": [b[0], s[0]], "lists": int(jp.sum())}
print(pd.DataFrame({"alone": [f"{100*a:+.2f} ± {100*b:.2f}" for a, b in R["alone"]], "beyond the average list": [f"{100*a[0]:+.2f} ± {100*a[1]:.2f}" if a else "" for a in R["beyond_average"]], "all together": [f"{100*a:+.2f} ± {100*b:.2f}" for a, b in R["together"]], "same person": [f"{100*a:+.2f} ± {100*b:.2f}" for a, b in R["same_alone"]], "same person, together": [f"{100*a:+.2f} ± {100*b:.2f}" for a, b in R["same_together"]]}, index=names).to_string()); print("Japan beyond the average list", [round(100 * z, 2) for z in R["japan"]["beyond_average"]], R["japan"]["lists"]); save_json("copying", R); print(round(time.time() - t, 1), "s")
