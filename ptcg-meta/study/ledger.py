"""Step 10.  Prediction ledger.  Lock what we expect before an event, score it afterwards.  1.0 = held up as well as on past events, 0 = worthless.
usage: python ledger.py lock NAME        after tables/grader/clinic/techs have run on the newest data
       python ledger.py score NAME [test]     after new events were added (test: score on events the lock already knew, only to check the code)"""
import sys, hashlib, datetime
from common import *
import clinic
LOCKS = os.path.join(HERE, "predictions"); os.makedirs(LOCKS, exist_ok=True); path = lambda n: os.path.join(LOCKS, n + ".json")
def adjusted(P, M):      # results with pilot strength removed
    ne = P.groupby("player_id").tid.transform("nunique"); st = ne.map({1: -.055, 2: -.014, 3: .022, 4: .045}).fillna(.10) + P.skill * 1.1; M = M.assign(o=M.tid.map(P.drop_duplicates("tid").set_index("tid")["order"]), adj=M.y - .5 - (M.uid.map(st) - M.ouid.map(st)).values); return M[M.deck != M.opp_deck]
def expected(P, M, least=40):      # every deck's result against the field of the current format, newest events counting most
    N = adjusted(P, M); last = P.order.max(); w = .6 ** (last - N.o.values); a = pd.DataFrame(dict(d=N.deck.values, q=N.opp_deck.values, s=N.adj.values * w, w=w)); mu = a.groupby("d")[["s", "w"]].sum(); dm = mu.s / (mu.w + 80); mm = a.groupby(["d", "q"])[["s", "w"]].sum(); cur = P[P.window == P.window[P.order == last].iloc[0]]; sh = cur.deck_id.value_counts(normalize=True); nm = P.drop_duplicates("deck_id").set_index("deck_id").deck_name; decks = []
    for d in sh.index[(sh * len(cur) >= least)]:
        if d == "other": continue
        q = sh.index[sh.index != d]; m = mm.loc[d].reindex(q).fillna(0); e = (m.s + 30 * (dm[d] - dm.reindex(q).fillna(0))) / (m.w + 30); decks.append(dict(deck=d, name=nm[d], share=round(100 * sh[d], 2), expected=round(100 * float(np.average(e, weights=sh[q])), 2)))
    return sorted(decks, key=lambda r: -r["expected"])
def lock(name):
    P = load("P1").set_index("uid"); decks = expected(P, load("M1")); T = pd.read_csv(os.path.join(OUT, "techs.csv")); T = T[(T.gain - T.elsewhere).abs() >= 2]
    G = json.load(open(os.path.join(OUT, "grader.json"))); bench = {"list grades": G["slope_across"][0] / G["slope_all"][0], "decks": json.load(open(os.path.join(OUT, "players.json"), encoding="utf-8"))["deck_choice"]["slope"], "techs": 1.}      # how the same scores came out on past events
    J = dict(benchmark=bench, name=name, locked=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), known_events=sorted(P.tid.unique().tolist()), decks=decks, techs=T[["card", "vs", "gain", "elsewhere"]].round(2).to_dict("records"), clinic=json.load(open(os.path.join(OUT, "clinic.json"), encoding="utf-8"))); J["fingerprint"] = hashlib.sha256(json.dumps(J, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if os.path.exists(path(name)): raise SystemExit("already locked: " + path(name))
    json.dump(J, open(path(name), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print("locked", J["locked"], "| decks", len(decks), "| tech pairs", len(J["techs"]), "| fingerprint", J["fingerprint"][:16]); [print(f"  {r['expected']:+.1f}  {r['name']} ({r['share']:.1f}% of the field)") for r in decks[:8] + decks[-4:]]
def score(name, test=False):
    J = json.load(open(path(name), encoding="utf-8")); f = J.pop("fingerprint"); assert f == hashlib.sha256(json.dumps(J, sort_keys=True, ensure_ascii=False).encode()).hexdigest(), "the locked file was changed"; P, cid, X, job, info = lists(); X = X.tocsr(); new = np.ones(len(P), bool) if not test else (P.order >= P.order.max() - 2).values
    if not test: new = ~P.tid.isin(J["known_events"]).values
    if not new.any(): raise SystemExit("no new events in the tables yet")
    M = load("M1"); K = J["clinic"]; Z = pilot_controls(P); R = {}; key = {(c[0], c[1]): i for i, c in enumerate(K["cards"])}; k2 = {c: key.get((info["name"].iloc[i], c[c.index("[") + 1:-1] if "[" in c else "")) for i, c in enumerate(cid)}; g = np.zeros(len(P)); D = {d["id"]: d for d in K["decks"]}
    for i in np.where(new & P.deck_id.isin(D).values)[0]: r = X[i]; g[i] = clinic.value({k2[cid[c]]: int(v) for c, v in zip(r.indices, r.data) if k2[cid[c]] is not None}, D[P.deck_id.iloc[i]], K)
    u = (new & P.deck_id.isin(D).values).astype(float); b, s = solve(*pieces(P, np.c_[g * u, u, Z])); R["list grades"] = [b[0], s[0], int(u.sum())]
    N = adjusted(P, M); N = N[N.tid.isin(P.tid[new].unique())]; e = {d["deck"]: d["expected"] / 100 for d in J["decks"]}; q = N.groupby(["tid", "deck"]).adj.agg(["mean", "size"]).reset_index(); q["e"] = q.deck.map(e); q = q.dropna(); q = q[q["size"] >= 60]; w = 1 / (.2 / q["size"] + .02 ** 2); c = lambda v: v - (v * w).groupby(q.tid).transform("sum") / w.groupby(q.tid).transform("sum"); x, y = c(q.e), c(q["mean"]); R["decks"] = [(w * x * y).sum() / (w * x * x).sum(), (w * x * x).sum() ** -.5, len(q)]
    ix = pd.Series(range(len(P)), index=P.index); Xc = X.tocsc(); gi = pd.factorize(cells(P))[0]; n = np.bincount(gi); nm = P.drop_duplicates("deck_id").set_index("deck_id").deck_name; m = M[M.tid.isin(P.tid[new].unique()) & (M.deck != M.opp_deck)]; r = (m.r - m.dsk).values; vs = m.opp_deck.map(nm).values; ui = ix[m.uid].values; T = []
    for t in J["techs"]:
        if t["card"] not in cid: continue
        v = np.asarray(Xc[:, [cid.get_loc(t["card"])]].todense()).ravel(); v = v - (np.bincount(gi, v) / n)[gi]; z = v[ui]; k = vs == t["vs"]; a, b_ = (z[k] ** 2).sum(), (z[~k] ** 2).sum()
        if a > 20 and b_ > 20: T.append(((t["gain"] - t["elsewhere"]) / 100, (z[k] * r[k]).sum() / a - (z[~k] * r[~k]).sum() / b_, .21 / a + .21 / b_))
    T = np.array(T); w = 1 / (T[:, 2] + .01 ** 2); R["techs"] = [(w * T[:, 0] * T[:, 1]).sum() / (w * T[:, 0] ** 2).sum(), (w * T[:, 0] ** 2).sum() ** -.5, len(T)]
    print("scored on", int(new.sum()), "lists from", P.tid[new].nunique(), "events" + (" the lock already knew (code check only)" if test else "")); R = {k: [v[0] / J["benchmark"][k], v[1] / J["benchmark"][k], v[2]] for k, v in R.items()}; [print(f"  {k:12s} {v[0]:+.2f} ± {v[1]:.2f}   (from {v[2]})") for k, v in R.items()]
    if not test: save_json("score_" + name, R)
if __name__ == "__main__":
    lock(sys.argv[2]) if sys.argv[1] == "lock" else score(sys.argv[2], len(sys.argv) > 3)
