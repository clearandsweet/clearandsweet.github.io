"""Japan: CL / JCS top lists and City League top-16 lists. Archetypes, card usage vs international, cards not yet in
English, rotation exposure, and what Japan's newest set changed (City Leagues before it vs since it).
Usage: python3 -I jp_analysis.py DATADIR [INTL_WINDOW=CUR]
"""
import os, sys, json
import numpy as np, pandas as pd
D = sys.argv[1]; WIN = sys.argv[2] if len(sys.argv) > 2 else "CUR"
P, O = os.path.join(D, "processed"), os.path.join(D, "out")
jl = pd.read_csv(os.path.join(P, "jp_lists.csv"), keep_default_na=False)
jc = pd.read_csv(os.path.join(P, "jp_list_cards.csv"), dtype={"number": str})
cm = pd.read_csv(os.path.join(P, "cards.csv"), dtype={"number": str}).set_index("card_key")
jc["jp_only"] = jc["card_key"].map(cm["in_english"]).fillna(1) == 0          # no English print yet
jc["legal_post"] = jc["card_key"].map(cm["legal_post"]).fillna(1).astype(int)
BASIC_E = {"Grass Energy", "Fire Energy", "Water Energy", "Lightning Energy", "Psychic Energy", "Fighting Energy", "Darkness Energy", "Metal Energy", "Fairy Energy"}
jc.loc[jc["name"].isin(BASIC_E), "legal_post"] = 1
def main_print(rows):
    """name -> card_key of the version most of these lists play (different cards can share a name)."""
    n = rows.drop_duplicates(["uid", "card_key"]).groupby(["name", "card_key"]).size().reset_index(name="n")
    return n.sort_values(["n", "card_key"], ascending=[False, True]).drop_duplicates("name").set_index("name")["card_key"]

# ---- City League archetypes come as Pokémon icons ("slowking kangaskhan-mega"): the same two Pokémon in either order are one
# archetype, named in the order used most ----
def pretty(icon):
    t = [w.capitalize() for w in icon.split("-")]
    if "Mega" in t: i = t.index("Mega"); t = ["Mega"] + t[:i] + t[i + 1:]
    return " ".join(t)
is_cl = jl["kind"] == "cityleague"
pair = jl["deck"].str.split().map(lambda t: " ".join(sorted(t)))
common = {}
for (p_, d_), n_ in jl[is_cl].groupby([pair.rename("pair"), "deck"]).size().sort_values().items(): common[p_] = d_
jl["arch"] = np.where(is_cl, pair.map(lambda p_: " / ".join(pretty(i) for i in common.get(p_, "").split()) or "?"), jl["deck"])

# ---- City League windows: "now" starts when Japan's newest set first turns up in the lists; "before" is everything earlier ----
cl_date = jl[is_cl].set_index("uid")["date"]
C0 = jc[jc["uid"].isin(cl_date.index)]
seen = pd.DataFrame({"set": C0["set"].values, "date": C0["uid"].map(cl_date).values, "uid": C0["uid"].values})
newest, CL_FROM = None, "0000"
if len(seen):
    first = seen.groupby("set")["date"].min()
    for s in first.sort_values(ascending=False).index:             # latest arrival played in at least 5% of the lists since then
        since = cl_date[cl_date >= first[s]]
        if first[s] > cl_date.min() and jc.loc[jc["set"] == s, "jp_only"].any() and seen.loc[seen["set"] == s, "uid"].nunique() >= 0.05 * len(since):
            newest, CL_FROM = s, first[s]; break
jl["kind2"] = np.where(is_cl & (jl["date"] < CL_FROM), "cityleague_earlier", jl["kind"])
maj_order = [e for e in jl.loc[jl["kind"] == "major"].drop_duplicates("uid")["uid"].str.extract(r"major(\d+)-")[0].dropna().astype(int).sort_values().unique()]
latest_major = f"major{maj_order[-1]}-" if maj_order else None
sel, bef = jl.loc[jl["kind2"] == "cityleague", "date"], jl.loc[jl["kind2"] == "cityleague_earlier", "date"]
out = {"cityleague_from": sel.min() if len(sel) else None, "cityleague_to": sel.max() if len(sel) else None, "newest_set": newest,
       "before_from": bef.min() if len(bef) else None, "before_to": bef.max() if len(bef) else None}
jl["kind3"] = np.where(jl["uid"].str.startswith(latest_major) if latest_major else False, "major_latest", "")
for kind in ("cityleague", "cityleague_earlier", "major", "major_latest"):
    L = jl[jl["kind3"] == "major_latest"] if kind == "major_latest" else jl[jl["kind2"] == kind]
    if L.empty: continue
    n = L["uid"].nunique()
    arch = L["arch"].replace("", "?").value_counts()
    out[kind] = {"lists": int(n), "events": int(L["uid"].str.split("-").str[0].nunique()), "event_names": sorted(L["event"].unique().tolist())[:5],
                 "archetypes": {k: {"lists": int(v), "share": v / n} for k, v in arch.head(25).items()}}
    C = jc[jc["uid"].isin(L["uid"])]
    inc = C.groupby("name").agg(lists=("uid", "nunique"), copies=("count", "sum"))
    inc["inclusion"] = inc["lists"] / n; inc["avg_copies"] = inc["copies"] / inc["lists"]
    jp_only = C[C["jp_only"]].groupby(["name", "set"]).agg(lists=("uid", "nunique"), copies=("count", "sum")).reset_index()
    jp_only["inclusion"] = jp_only["lists"] / n; jp_only["avg_copies"] = jp_only["copies"] / jp_only["lists"]
    jp_only.sort_values(["inclusion", "name"], ascending=[False, True]).to_csv(os.path.join(O, f"jp_{kind}_new_cards.csv"), index=False)
    out[kind]["new_jp_only_cards_top"] = jp_only.sort_values(["inclusion", "name"], ascending=[False, True]).head(20)[["name", "set", "inclusion", "avg_copies"]].to_dict("records")
    rc = C[C["legal_post"] == 0].groupby("uid")["count"].sum().reindex(L["uid"]).fillna(0)
    out[kind]["avg_rotating_cards_per_list"] = float(rc.mean())
    # compare with international inclusion
    intl = pd.read_csv(os.path.join(O, f"card_inventory_{WIN}.csv")).groupby("name")["inclusion_name"].first()
    inc["intl_inclusion"] = inc.index.map(intl).fillna(0)
    inc["jp_minus_intl"] = inc["inclusion"] - inc["intl_inclusion"]
    inc.sort_values(["lists", "copies"], ascending=False).to_csv(os.path.join(O, f"jp_{kind}_card_inventory.csv"))
    out[kind]["biggest_jp_overindex"] = inc[inc["lists"] >= 5].sort_values("jp_minus_intl", ascending=False).head(15)[["inclusion", "intl_inclusion"]].round(3).reset_index().to_dict("records")
    out[kind]["biggest_jp_underindex"] = inc[inc["intl_inclusion"] >= 0.05].sort_values("jp_minus_intl").head(15)[["inclusion", "intl_inclusion"]].round(3).reset_index().to_dict("records")
    out[kind]["budew_inclusion"] = float(inc["inclusion"].get("Budew", 0))

# ---- before vs since the newest set: archetype and card shares among top-16 lists; standard errors treat each City League as one draw ----
def shift(hit_by_list, L, min_share):
    """hit_by_list: DataFrame uid x key (0/1). Share of lists before and since, change, and its standard error clustered by event."""
    ev = L["uid"].str.split("-").str[0]; now = (L["kind2"] == "cityleague").values; H = hit_by_list.reindex(L["uid"]).fillna(0); rows = {}
    for side, m in (("before", ~now), ("now", now)):
        h, e = H[m], ev[m].values; p = h.mean(); k = pd.Series(1, index=e).groupby(level=0).sum()
        r = h.sub(p).groupby(e).sum(); rows[side], rows[side + "_se"] = p, np.sqrt((r ** 2).sum() * len(k) / (len(k) - 1)) / len(h)
    T = pd.DataFrame(rows); T["change"] = T["now"] - T["before"]; T["change_se"] = np.hypot(T["before_se"], T["now_se"])
    T["lists_before"], T["lists_now"] = H[~now].sum().astype(int), H[now].sum().astype(int)
    T = T[T[["before", "now"]].max(axis=1) >= min_share].drop(columns=["before_se", "now_se"]); T.index.name = "name"
    return T.sort_values("change", ascending=False)
L = jl[jl["kind2"].isin(["cityleague", "cityleague_earlier"])]
if len(sel) and len(bef):
    A = shift(pd.crosstab(L["uid"], L["arch"]), L, 0.01); A.to_csv(os.path.join(O, "jp_trend_archetypes.csv"))
    X = jc[jc["uid"].isin(L["uid"])].drop_duplicates(["uid", "name"]); K = shift(pd.crosstab(X["uid"], X["name"]), L, 0.03)
    v = main_print(jc[jc["uid"].isin(L["uid"])]).reindex(K.index); K["legal_post"] = np.where(K.index.isin(BASIC_E), 1, v.map(cm["legal_post"]).fillna(1)).astype(int)
    K["jp_only"] = (v.map(cm["in_english"]).fillna(1) == 0).astype(int); K["marks"] = v.map(cm["marks"]).fillna("")
    K.to_csv(os.path.join(O, "jp_trend_cards.csv"))
    wk = L.assign(week=pd.to_datetime(L["date"]).dt.to_period("W-SUN").dt.start_time.dt.date.astype(str))
    W = pd.crosstab(wk["week"], wk["arch"]); W[[a for a in A.index if a in W]].div(wk.groupby("week").size(), axis=0).assign(lists=wk.groupby("week").size()).to_csv(os.path.join(O, "jp_trend_weekly.csv"))
json.dump(out, open(os.path.join(O, "jp_summary.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=float)
print({k: v for k, v in out.items() if not isinstance(v, dict)})
for k, v in out.items():
    if not isinstance(v, dict): continue
    print(k, v["lists"], "lists /", v["events"], "events; avg rotating cards", round(v["avg_rotating_cards_per_list"], 1), "budew", round(v["budew_inclusion"], 3))
    print("  archetypes:", [(a, x["lists"]) for a, x in list(v["archetypes"].items())[:12]])
    print("  new JP-only cards:", [(r["name"], r["set"], round(r["inclusion"], 3)) for r in v["new_jp_only_cards_top"][:12]])
if len(sel) and len(bef):
    print("biggest shifts since", newest, "\n", (A.assign(**{c: A[c] * 100 for c in ("before", "now", "change", "change_se")})).round(1).iloc[np.r_[0:8, -8:0]].to_string())
