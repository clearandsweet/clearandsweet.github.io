"""Per-list resource features (per game) for the CE regression, across every event.
Usage: python3 -I features.py DATADIR [N_SIMS=300] [WORKERS]
Writes DATADIR/out/list_features.csv.gz. Events are simulated in parallel, each with its own random seed, so the
result does not depend on the number of workers.
"""
import os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardattrs import load_attrs
from engine_model import sim_list_rows, engine_uses
import model_config as C
GROUPS = C.COMPONENT_GROUPS
ENG = set(C.ENGINES)

def add(vec, comp, mult, prefix):
    for g, x in C.group_units(comp, mult).items():
        vec[f"{prefix}{g}"] = vec.get(f"{prefix}{g}", 0) + x

def one_event(job):
    """Feature rows of one event. job: (tid, players, list rows, game records, attrs, opponent context, simulations per list)"""
    tid, pl, lc, rec, attrs, opp, ns = job
    rng = np.random.default_rng([11, int(tid)])
    lists = {t: g for t, g in lc.groupby("tp_id")}
    rows = []
    for p in pl.itertuples():
        g = lists.get(p.tp_id)
        if g is None: continue
        vec = {}
        for r in sim_list_rows(g, attrs, rng, ENG, n=ns):
            if not r["engine_copies"]: continue        # only prints without the Ability / attack
            eng = C.ENGINES[r["name"]]
            u = engine_uses(eng, r, opp[p.window])
            add(vec, eng["value"], u, "eng_")
            vec[f"uses::{r['name']}"] = u
        tr = g[g["cat"] == "trainer"]
        sup_cnt = sum(c for k, c in zip(tr["card_key"], tr["count"]) if attrs.get(k, {}).get("is_supporter"))
        sup_scale = min(1.0, 6.5 / max(sup_cnt * 0.68, 1e-9))
        for k, nm, c in zip(tr["card_key"], tr["name"], tr["count"]):
            comp = C.TRAINER_COMPONENTS.get(nm)
            if not comp: continue
            plays = c * 0.68 * (sup_scale if attrs.get(k, {}).get("is_supporter") else 1.0) * C.TRAINER_PLAYABLE.get(nm, 1.0)
            add(vec, comp, plays, "tr_")
        w, l, t = rec.get(p.tp_id, (np.nan, np.nan, np.nan))
        rows.append({"uid": p.uid, "tid": p.tid, "tp_id": p.tp_id, "player_id": p.player_id, "deck_id": p.deck_id, "sup_id": p.sup_id,
                     "window": p.window, "day2": p.day2, "topcut": p.topcut, "W": w, "L": l, "T": t, **vec})
    return tid, rows

def main():
    D = sys.argv[1]; NS = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else max(1, min(6, (os.cpu_count() or 2) - 2))
    P, O = os.path.join(D, "processed"), os.path.join(D, "out")
    attrs = load_attrs(D)
    ev = pd.read_csv(os.path.join(O, "events_windows.csv"), dtype={"tid": str})
    pl = pd.read_csv(os.path.join(P, "players.csv"), dtype={"tid": str})
    pl = pl[pl["has_list"] == 1].copy()
    pl["window"] = pl["tid"].map(dict(zip(ev["tid"], ev["window"])))
    pl["uid"] = pl["tid"] + ":" + pl["tp_id"].astype(str)
    lc = pd.read_csv(os.path.join(P, "list_cards.csv"), dtype={"tid": str, "number": str}, usecols=["tid", "tp_id", "cat", "card_key", "name", "count"])
    gm = pd.read_csv(os.path.join(O, "player_matches_long.csv.gz"), dtype={"tid": str})
    rec = gm.groupby(["tid", "player"])[["w", "l", "t"]].sum()
    # opponent context per window (for matchup-dependent triggers)
    names = lc.groupby([lc["tid"] + ":" + lc["tp_id"].astype(str)])["name"].agg(set)
    opp = {}
    for w, g in pl.groupby("window"):
        s = names.reindex(g["uid"]).dropna()
        def frac(S): return float(np.mean([bool(x & S) for x in s]))
        opp[w] = {"dragon_deck": frac({"Dragapult ex", "N's Zekrom", "Raging Bolt ex"}), "cursed_blast": frac(C.CURSED_BLAST),
                  "munkidori": frac(C.COUNTER_MOVERS), "ex_attackers": 0.7}
    by_lc = {t: g for t, g in lc.groupby("tid")}
    jobs = [(t, g, by_lc[t], {k: tuple(v) for k, v in zip(rec.loc[t].index, rec.loc[t].values)}, attrs, opp, NS) for t, g in pl.groupby("tid")]
    jobs.sort(key=lambda j: -len(j[1]))                 # biggest events first, so the workers finish together
    t0, done = time.time(), {}
    with ProcessPoolExecutor(workers) as ex:
        for t, rows in ex.map(one_event, jobs):
            done[t] = rows; print(t, len(rows), "lists", round(time.time() - t0), "s", flush=True)
    rows = [r for t in sorted(done) for r in done[t]]
    F = pd.DataFrame(rows).fillna({c: 0 for c in set().union(*[r.keys() for r in rows]) if c.startswith(("eng_", "tr_", "uses::"))})
    for g in GROUPS:
        F[g] = F.get(f"eng_{g}", 0) + F.get(f"tr_{g}", 0)
    F.to_csv(os.path.join(O, "list_features.csv.gz"), index=False, compression="gzip")
    print("wrote", len(F), "rows;", F[list(GROUPS)].describe().T[["mean", "std"]].round(2).to_string())

if __name__ == "__main__":
    main()
