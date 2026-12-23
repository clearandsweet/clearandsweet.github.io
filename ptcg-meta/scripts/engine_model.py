"""Shared engine logic: per-list simulation rows and expected uses per game for Ability/Attack engines.
Used by models.py (report tables) and features.py (regression features) so both use identical math."""
import numpy as np
import model_config as C
from access_sim import simulate

def sim_list_rows(g, attrs, rng, target_names, n=None):
    """g: DataFrame of one list (card_key, name, count). Returns list of dicts, one per target name in the list.
    All prints of a name count together. `copies` and acc_* cover every print; `engine_copies` and inplay_* only the
    prints that have the Ability or attack in ENGINES (attrs['engine_ok']).
    An evolved Pokémon is in play at most as often as the Pokémon it evolves from: its own Basic was accessible a turn
    earlier (Stage 1, or Stage 2 with Rare Candy in the list); without Rare Candy a Stage 2 also needs its Stage 1 a
    turn earlier and its Basic two turns earlier. With no such card in the list (Slowking only copies its attack) it is
    never in play."""
    rows = list(zip(g["card_key"], g["count"]))
    copies = {}
    for k, c in rows: copies[k] = copies.get(k, 0) + int(c)
    by_name = {}
    for k in sorted(copies, key=lambda k: (-copies[k], k)): by_name.setdefault(attrs.get(k, {}).get("name", k), []).append(k)
    names = [nm for nm in g["name"].unique() if nm in target_names and nm in by_name]
    if not names:
        return []
    candy = "Rare Candy" in by_name
    groups, below = {}, {}
    for nm in names:
        keys = by_name[nm]; a = attrs[keys[0]]
        groups[nm] = keys
        ok = [k for k in keys if attrs[k]["engine_ok"]]
        if ok and len(ok) < len(keys): groups[(nm, "engine")] = ok
        if a["stage"] in (1, 2):
            # (name it needs, how many turns earlier)
            below[nm] = [(a["basic"], 1)] if a["stage"] == 1 or candy else [(a["evolves_from"], 1), (a["basic"], 2)]
            for b, _ in below[nm]:
                if b in by_name: groups.setdefault(b, by_name[b])
    res = simulate(rows, attrs, groups, rng, n=n, max_turn=8)
    grass = int(g.loc[g["name"] == "Grass Energy", "count"].sum())
    metal = int(g.loc[g["name"] == "Metal Energy", "count"].sum())
    out = []
    for nm in names:
        r = res[nm]
        ok = [k for k in groups[nm] if attrs[k]["engine_ok"]]
        inplay = {}
        for side in ("first", "second"):
            cnt = np.array(res[(nm, "engine") if (nm, "engine") in res else nm][f"count_{side}"]) if ok else np.zeros(8)
            for b, need in below.get(nm, []):
                bc = np.array(res[b][f"count_{side}"]) if b in res else np.zeros(8)
                cnt = np.minimum(cnt, np.concatenate([np.zeros(need), bc[:-need]]))
            inplay[side] = cnt.round(3).tolist()
        out.append({"card_key": groups[nm][0], "name": nm, "copies": r["copies"], "engine_copies": sum(copies[k] for k in ok), "prized_all": r["prized_all"],
                    **{f"acc_first_{t+1}": v for t, v in enumerate(r["acc_first"])},
                    **{f"acc_second_{t+1}": v for t, v in enumerate(r["acc_second"])},
                    **{f"accnp_first_{t+1}": v for t, v in enumerate(r["acc_np_first"])},
                    **{f"accnp_second_{t+1}": v for t, v in enumerate(r["acc_np_second"])},
                    **{f"inplay_first_{t+1}": v for t, v in enumerate(inplay["first"])},
                    **{f"inplay_second_{t+1}": v for t, v in enumerate(inplay["second"])},
                    "grass": grass, "metal": metal})
    return out

ALIVE = np.array(C.P_ALIVE[:8])

def trigger_vec(eng, row, opp_avg):
    t = eng["trigger"]
    if isinstance(t, (int, float)): return np.full(8, float(t))
    if t == "grass_in_hand":
        g = max(row["grass"], 0); return np.full(8, 1 - (1 - min(g, 30) / 45) ** 6)
    if t == "metal_top4":
        m = max(row["metal"], 0); return np.full(8, 4 * m / 45)        # expected Metal Energy attached per use
    if t == "ko_last_turn":
        return np.array([0, 0, 0.35, 0.55, 0.6, 0.6, 0.6, 0.6])
    if t == "dragon_opp": return np.full(8, opp_avg["dragon_deck"])
    if t == "cursed_blast_opp": return np.full(8, opp_avg["cursed_blast"])
    if t == "munkidori_opp": return np.full(8, opp_avg["munkidori"])
    if t == "ex_opp": return np.full(8, opp_avg["ex_attackers"] * 0.5)
    return np.full(8, 0.5)

def engine_uses(eng, r, opp_avg):
    """Expected uses per game for the whole set of copies in the list (not per copy)."""
    trig = trigger_vec(eng, r, opp_avg)
    vals = []
    for side in ("first", "second"):
        inplay = np.array([r[f"inplay_{side}_{t}"] for t in range(1, 9)])
        surv = eng.get("surv", 0.92) ** np.maximum(0, np.arange(1, 9) - 2)
        decay = np.maximum(0, 1 - eng.get("decay", 0) * np.maximum(0, np.arange(1, 9) - 2))
        n_on = np.minimum(inplay, eng["cap"]) * surv * decay
        kind = eng["kind"]
        if kind == "turn" and eng["trigger"] == "grass_in_hand":
            eg = max(6 * min(r["grass"], 30) / 45, trig[0])          # expected basic Grass in hand
            uses = (ALIVE * np.minimum(n_on, eg)).sum()
        elif kind == "turn":
            uses = (ALIVE * n_on * trig).sum()
        elif kind in ("turn1", "passive", "attack"):
            uses = (ALIVE * np.minimum(n_on, 1) * trig).sum()
            if kind == "attack":
                uses = min(uses, C.BUDEW_LOCK_TURNS[side]) if r["name"] == "Budew" else min(uses, 2)
        elif kind == "early_attack":
            base = list(eng.get("turn_weights", [1, 0.5, 0.2]))
            tw = np.array(([0] + base if side == "first" else base) + [0] * 8)[:8]   # going first: no attack on turn 1
            uses = float((np.minimum(inplay, 1) * tw).sum())
        elif kind == "play":
            uses = float(np.max(np.minimum(inplay, eng["cap"]))) * trig[0]
        elif kind == "first":
            uses = float(min(inplay[0], 1)) * trig[0]
        vals.append(uses)
    return min(float(np.mean(vals)), eng.get("max_uses", 99))
