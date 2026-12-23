"""Assemble out/*.csv|json into a single JSON payload and inject it into the report template.
Usage: python3 -I build_report.py DATADIR TEMPLATE OUTPUT_HTML
"""
import datetime, json, os, sys, math
import numpy as np, pandas as pd
D, TPL, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
O = os.path.join(D, "out")
def rd(f, **k):
    p = os.path.join(O, f)
    return pd.read_csv(p, **k) if os.path.exists(p) else pd.DataFrame()
def recs(df, cols=None, n=None, rnd=4):
    if df.empty: return []
    if cols: df = df[[c for c in cols if c in df.columns]]
    if n: df = df.head(n)
    df = df.replace([np.inf, -np.inf], np.nan)
    out = []
    for r in df.to_dict("records"):
        out.append({k: (None if (isinstance(v, float) and math.isnan(v)) else (round(v, rnd) if isinstance(v, float) else v)) for k, v in r.items()})
    return out
summary = json.load(open(os.path.join(O, "summary.json")))
ev = rd("events_windows.csv", dtype={"tid": str})
P = {}
P["generated"] = datetime.date.today().isoformat()
P["windows"] = summary["windows"]
P["events"] = recs(ev, ["tid", "type", "city", "date", "players", "n_lists", "window"])
arch = rd("archetypes_CUR.csv")
surv = rd("archetype_survivability_CUR.csv")
if not surv.empty:
    arch = arch.merge(surv[["deck_id", "tier", "avg_rotating_cards", "namesake", "namesake_rotating", "core_rotating_cards"]], on="deck_id", how="left")
P["archetypes"] = recs(arch, ["rank", "deck_id", "name", "players", "share", "day2", "day2_rate", "day2_rate_lo", "day2_rate_hi", "day2_lift", "day2_lift_shrunk",
                              "topcut", "topcut_rate", "wr_all", "wr_nonmirror", "wr_nonmirror_se", "games_nonmirror", "tier", "avg_rotating_cards",
                              "namesake", "namesake_rotating", "core_rotating_cards"], n=100)
P["archetypes_worlds"] = recs(rd("archetypes_WORLDS.csv"), ["deck_id", "name", "players", "share", "day2", "day2_rate", "day2_lift", "topcut", "wr_nonmirror"], n=40)
P["superarchetypes"] = recs(rd("superarchetypes_CUR.csv"), ["sup_id", "name", "players", "share", "day2_rate", "day2_lift", "wr_nonmirror"], n=40)
P["archetypes_s27"] = recs(rd("archetypes_S27.csv"), ["deck_id", "name", "players", "share", "day2", "day2_rate", "day2_lift", "topcut", "wr_nonmirror"], n=60)
P["archetypes_season"] = recs(rd("archetypes_season_2027.csv"), ["deck_id", "name", "players", "share", "day2", "day2_rate", "day2_lift", "topcut", "wr_nonmirror"], n=60)
P["archetypes_post_g_all"] = recs(rd("archetypes_post_G_rotation_all.csv"), ["deck_id", "name", "players", "share", "day2_lift", "wr_nonmirror"], n=60)
inv = rd("card_inventory_CUR.csv")
_top = inv.sort_values("lists", ascending=False).drop_duplicates("name").set_index("name")["marks"].to_dict()
P["marks_by_name"] = {k: (v if isinstance(v, str) else "") for k, v in _top.items()}
P["cards"] = recs(inv, ["card_key", "name", "cat", "lists", "inclusion", "avg_copies", "inclusion_day2", "inclusion_topcut", "day2_lift", "marks", "legal_post"], n=400)
P["n_cards_seen"] = int(len(inv))
P["replacements"] = recs(rd("rotation_replacements_CUR.csv"), n=60)
tiers = surv.groupby(surv["tier"].str.split(" ").str[0]).agg(archetypes=("deck_id", "size"), share=("share", "sum")).reset_index() if not surv.empty else pd.DataFrame()
P["tiers"] = recs(tiers)
P["projection"] = recs(rd("post_rotation_naive_projection_CUR.csv"), ["deck_id", "name", "share", "day2_lift", "tier", "avg_rotating_cards", "proj_share_naive"], n=25)
for tag in ("CUR", "CUR_day2"):
    p = os.path.join(O, f"budew_itemlock_{tag}.json")
    if os.path.exists(p): P[f"budew_{tag}"] = json.load(open(p, encoding="utf-8"))
P["support"] = recs(rd("support_playdown_CUR.csv"))
P["support_day2"] = recs(rd("support_playdown_CUR_day2.csv"))
sba = rd("support_playdown_by_archetype_CUR.csv")
if not sba.empty:
    names = rd("archetypes_CUR.csv").set_index("deck_id")["name"]
    sba["archetype"] = sba["deck_id"].map(names).fillna(sba["deck_id"])
P["support_by_arch"] = recs(sba)
P["pokemon_rank"] = recs(rd("pokemon_rankings_CUR.csv"))
P["engines"] = recs(rd("advantage_pokemon_CUR.csv"))
tr = rd("advantage_trainers_CUR.csv")
cvf = rd("card_value_fit.csv")
if not tr.empty and not cvf.empty:
    tr = tr.merge(cvf[["name", "measured_wr", "predicted_wr", "residual_wr"]].drop_duplicates("name"), on="name", how="left")
P["trainers"] = recs(tr[tr["ce_per_play"].notna()] if not tr.empty else tr, ["name", "type", "field_inclusion", "avg_copies", "plays_per_game", "ce_per_play", "why", "breakdown", "playable",
                                                                            "advantage_ce_per_game", "meta_advantage_ce_per_100_games", "ce_per_play_fitted",
                                                                            "vs_avg_supporter", "advantage_fitted_ce_per_game", "meta_fitted_ce_per_100_games",
                                                                            "measured_wr", "predicted_wr", "residual_wr", "legal_post_rotation"], n=90)
P["damage"] = recs(rd("damage_value_CUR.csv"))
P["defenders"] = recs(rd("defender_pool_CUR.csv"), ["deck_id", "defender", "hp", "prizes", "share"], n=30)
dm = os.path.join(O, "damage_meta_CUR.json")
P["damage_meta"] = json.load(open(dm)) if os.path.exists(dm) else {}
jpm = json.load(open(os.path.join(D, "cards", "jp_print_marks.json")))
P["jp_reprints_H"] = sum(1 for v in jpm.values() if v == "H")
P["jp_reprints_legal"] = sum(1 for v in jpm.values() if v in ("I", "J", "K"))
P["n_matches"] = int(sum(1 for _ in open(os.path.join(D, "processed", "matches.csv"))) - 1)
mu = rd("matchups_CUR.csv")
P["matchups"] = recs(mu)
P["opp_features"] = recs(rd("opponent_features_CUR.csv").rename(columns={"Unnamed: 0": "deck_id"}), n=30)
cv = rd("card_value_per_copy.csv")
if not cv.empty:
    cv = cv[cv["within_arch_sd"] > 0.12].copy()
    cv["type"] = [("Pokémon" if "[" in str(c) else "Trainer/Energy") for c in cv["card"]]
P["card_values"] = recs(cv, ["card", "name", "type", "merged_with", "lists", "avg_copies", "within_arch_sd", "wr_per_copy", "wr_per_copy_se",
                             "d2_pp_per_copy", "d2_se", "legal_post"])
cnt = rd("card_count_effects.csv")
P["count_effects"] = recs(cnt, ["deck_id", "archetype", "card", "copies", "baseline_copies", "lists", "share_of_archetype", "raw_wr", "raw_day2",
                                "wr_effect", "wr_se", "wr_q", "d2_effect", "d2_se", "d2_q"])
P["copy_curves"] = recs(rd("engine_copy_curves.csv"))
P["ce_weights"] = recs(rd("ce_weights_fitted.csv"))
P["ce_listlevel"] = recs(rd("ce_fit_listlevel.csv"))
P["card_value_fit"] = recs(cvf)
fm = os.path.join(O, "ce_fit_meta.json")
P["ce_meta"] = json.load(open(fm)) if os.path.exists(fm) else {}
# round 3: CE cross-validation, weight drivers, Power
cvx = rd("ce_cv.csv", keep_default_na=False, dtype={"model": str})
if not cvx.empty:
    nul = cvx[cvx["model"] == "null"].set_index("outcome")["oos_mse"]
    cvx["skill_vs_null"] = 1 - cvx["oos_mse"] / cvx["outcome"].map(nul)
P["ce_cv"] = recs(cvx)
drv = rd("ce_weight_drivers.csv")
P["ce_drivers"] = recs(drv[drv["outcome"] == "wr"].groupby("group").head(4)) if not drv.empty else []
pc = rd("power_cards_CUR.csv")
P["power_cards"] = recs(pc[pc["lists"] >= 30] if not pc.empty else pc, ["cat", "name", "top_archetype", "lists", "inclusion", "copies", "legal_post", "hp", "prizes",
                                                                        "effect_hand", "effect_fitted", "offense", "liability", "power_hand", "power_fitted", "power_per_copy"])
pa = rd("power_archetypes_CUR.csv")
P["power_arch"] = recs(pa[pa["lists"] >= 15] if not pa.empty else pa, ["deck_id", "name", "lists", "effect_hand", "offense_prizes", "liability_prizes", "power_hand",
                                                                       "power_fitted", "power_data", "power_H_hand", "H_share_of_power", "wr", "games", "pred_wr", "wr_vs_pred", "day2_rate"])
P["power_valid"] = recs(rd("power_validation.csv"))
for f, k in (("power_meta.json", "power_meta"), ("power_calibration.json", "power_cal")):
    fp = os.path.join(O, f)
    P[k] = json.load(open(fp)) if os.path.exists(fp) else {}
# event breakdown (event_compare.py): latest event at top level, every current event under out/event/<tid>/
def load_event(d):
    ecj = os.path.join(d, "event_compare.json")
    if not os.path.exists(ecj): return None
    r = lambda f, **k: pd.read_csv(os.path.join(d, f), **k) if os.path.exists(os.path.join(d, f)) else pd.DataFrame()
    es = json.load(open(ecj))
    phs = r("event_phase_shares.csv", dtype={"tid": str})
    phs = phs[(phs["level"] == "family") & (phs["key"] == es["family"])]
    conv = r("event_conversion.csv")
    lch = r("event_list_changes.csv").rename(columns={"Unnamed: 0": "name"})
    lch = lch.reindex(lch["d_copies"].abs().sort_values(ascending=False).index)
    return {"summary": es, "phase": recs(phs[["tid", "event", "phase", "count", "share"]]),
            "fam_by_event": recs(r("event_family_by_event.csv", dtype={"tid": str})),
            "conversion": recs(conv[conv["players"] >= 10]), "progress": recs(r("event_round_progress.csv", dtype={"tid": str})),
            "matchups": recs(r("event_family_matchups.csv").rename(columns={"Unnamed: 0": "opp_deck"})),
            "skill": recs(r("event_pilot_skill.csv", dtype={"tid": str})), "list_changes": recs(lch, n=40)}
ec = load_event(O)
if ec:
    P["event_cmp"] = ec
    P["event_cmp_all"] = {}
    ed = os.path.join(O, "event")
    for t in sorted(os.listdir(ed)) if os.path.isdir(ed) else []:
        w0 = ec["summary"]["window"]
        if t in set(ev.loc[ev["window"].isin(["S27", "CUR"] if w0 in ("S27", "CUR") else [w0]), "tid"]):
            x = load_event(os.path.join(ed, t))
            if x: P["event_cmp_all"][t] = x
jp = os.path.join(O, "jp_summary.json")
P["jp"] = json.load(open(jp, encoding="utf-8")) if os.path.exists(jp) else {}
P["jp_new_cards"] = recs(rd("jp_cityleague_new_cards.csv"), n=25)
P["jp_trend"], P["jp_trend_cards"] = recs(rd("jp_trend_archetypes.csv")), recs(rd("jp_trend_cards.csv"))
_cards = pd.read_csv(os.path.join(D, "processed", "cards.csv"), usecols=["name", "subtypes"], keep_default_na=False)
P["n_cards_all"] = int(len(_cards))
P["ace_names"] = sorted(_cards.loc[_cards["subtypes"].str.contains("ACE SPEC"), "name"].unique())
P["share_by_event"] = recs(rd("archetype_share_by_event.csv").rename(columns={"Unnamed: 0": "deck_id", "deck_id": "deck_id"}), n=400)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model_config as C
P["knobs"] = {"P_ALIVE": C.P_ALIVE, "PRIZE_TO_CE": C.PRIZE_TO_CE, "REALIZATION": C.REALIZATION, "CE": C.CE, "BUDEW_LOCK_TURNS": C.BUDEW_LOCK_TURNS,
              "SUPPORT": C.SUPPORT, "dig": __import__("access_sim").PARAMS["dig"]}
tpl = open(TPL, encoding="utf-8").read()
assert tpl.count("/*__DATA__*/null") == 1, "the template has no single place for the data"
html = tpl.replace("/*__DATA__*/null", json.dumps(P, ensure_ascii=False, default=float))
open(OUT, "w", encoding="utf-8", newline="\n").write(html)
print("wrote", OUT, round(len(html) / 1024), "KB")
