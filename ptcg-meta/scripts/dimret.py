"""Diminishing returns by simulation: expected uses per game of an engine at 1..4 copies, in real lists.
Usage: python3 -I dimret.py DATADIR [LISTS_PER_CARD=40] [N_SIMS=500] [WORKERS]
Writes out/engine_copy_curves.csv (card, archetype, copies, uses_per_game, marginal_uses). Cards run in parallel, each
with its own random seed, so the result does not depend on the number of workers.
"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardattrs import load_attrs
from engine_model import sim_list_rows, engine_uses
from access_sim import SEARCHERS
import model_config as C
OPP = {"dragon_deck": 0.3, "cursed_blast": 0.12, "munkidori": 0.4, "ex_attackers": 0.7}
PROTECT = set(SEARCHERS) | {"Lillie's Determination", "Judge", "Rare Candy", "Pokégear 3.0", "Boss's Orders"}

def one_card(job):
    """job: (card name, seed, attrs, simulations, [(archetype, [list, ...]), ...])"""
    name, seed, attrs, ns, archs = job
    eng, rng, rows = C.ENGINES[name], np.random.default_rng([5, seed]), []
    for arch, lists in archs:
        for k in range(1, 5):
            vals = []
            for g0 in lists:
                g = g0.copy()
                mine = g[g["name"] == name].sort_values("count", ascending=False)
                key = next(x for x in mine["card_key"] if attrs[x]["engine_ok"])
                diff = int(mine["count"].sum()) - k
                g = g[g["name"] != name]
                g = pd.concat([g, pd.DataFrame([{"card_key": key, "name": name, "count": k, "cat": "pokemon"}])], ignore_index=True)
                if diff > 0:
                    g = pd.concat([g, pd.DataFrame([{"card_key": "__filler__", "name": "__filler__", "count": diff, "cat": "trainer"}])], ignore_index=True)
                elif diff < 0:  # cut copies of the most-played non-search, non-draw Trainer(s) to keep 60
                    need = -diff
                    tr = g[(g["cat"] == "trainer") & ~g["name"].isin(PROTECT)].sort_values("count", ascending=False)
                    for idx in tr.index:
                        take = min(need, int(g.loc[idx, "count"]))
                        g.loc[idx, "count"] -= take; need -= take
                        if need == 0: break
                r = next((x for x in sim_list_rows(g, attrs, rng, {name}, n=ns) if x["name"] == name), None)
                vals.append(engine_uses(eng, r, OPP) if r else 0.0)
            rows.append({"card": name, "archetype": arch, "lists": len(lists), "copies": k, "uses_per_game": float(np.mean(vals))})
    return rows

def main():
    D = sys.argv[1]; K = int(sys.argv[2]) if len(sys.argv) > 2 else 40; NS = int(sys.argv[3]) if len(sys.argv) > 3 else 500
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else max(1, min(6, (os.cpu_count() or 2) - 2))
    O, P = os.path.join(D, "out"), os.path.join(D, "processed")
    attrs = load_attrs(D)
    F = pd.read_csv(os.path.join(O, "list_features.csv.gz"), dtype={"tid": str}, usecols=["uid", "deck_id"])
    lc = pd.read_csv(os.path.join(P, "list_cards.csv"), dtype={"tid": str, "number": str}, usecols=["tid", "tp_id", "cat", "card_key", "name", "count"])
    lc["uid"] = lc["tid"] + ":" + lc["tp_id"].astype(str)
    lc = lc[lc["uid"].isin(set(F["uid"]))]
    deck = F.set_index("uid")["deck_id"]
    users = lc[lc["card_key"].map(lambda k: attrs.get(k, {}).get("engine_ok", False))].groupby("name")["uid"].unique()
    picks = {}
    for name in C.ENGINES:
        if name not in users.index or len(users[name]) < 60: continue
        arch = deck.loc[users[name]]; n = arch.value_counts()
        picks[name] = [(a, [u for u in users[name] if deck.get(u) == a][:K]) for a in n.index[:2] if n[a] >= 40]
    need = {u for v in picks.values() for _, us in v for u in us}
    LISTS = {u: g[["card_key", "name", "count", "cat"]].reset_index(drop=True) for u, g in lc[lc["uid"].isin(need)].groupby("uid")}
    jobs = [(n, i, attrs, NS, [(a, [LISTS[u] for u in us]) for a, us in v]) for i, (n, v) in enumerate(picks.items()) if v]
    with ProcessPoolExecutor(workers) as ex:
        R = pd.DataFrame([r for rows in ex.map(one_card, jobs) for r in rows])
    R["marginal_uses"] = R.groupby(["card", "archetype"])["uses_per_game"].diff().fillna(R["uses_per_game"])
    R["uses_per_copy_avg"] = R["uses_per_game"] / R["copies"]
    R.to_csv(os.path.join(O, "engine_copy_curves.csv"), index=False)
    print(R[R["card"].isin(["Teal Mask Ogerpon ex", "Latias ex", "Drakloak", "Budew", "Munkidori", "Fezandipiti ex"])].round(2).to_string())

if __name__ == "__main__":
    main()
