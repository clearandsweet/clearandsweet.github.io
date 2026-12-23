"""Consistency checks on the processed tables. Run it after build_dataset.py; it reads .csv or .csv.gz.
Usage: python3 -I validate.py DATADIR
Prints one line per check. FAIL = the data contradicts itself or the rules; note = worth knowing, not an error.
Exit code 1 if anything FAILs.
"""
import os, sys, json
import numpy as np, pandas as pd
D = sys.argv[1]; P = os.path.join(D, "processed")
BASIC_E = {f"{t} Energy" for t in ("Grass", "Fire", "Water", "Lightning", "Psychic", "Fighting", "Darkness", "Metal", "Fairy")}
def rd(name, **k):
    p = os.path.join(P, name)
    return pd.read_csv(p if os.path.exists(p) else p + ".gz", **k)
fails = 0
def check(ok, label, detail="", note=False):
    global fails
    tag = "ok  " if ok else ("note" if note else "FAIL")
    fails += (not ok) and (not note)
    print(f"{tag} {label}" + (f": {detail}" if detail and not ok else ""))
ev = rd("events.csv", dtype={"tid": str}); pl = rd("players.csv", dtype={"tid": str}, low_memory=False)
lc = rd("list_cards.csv", dtype={"tid": str, "number": str}, low_memory=False); m = rd("matches.csv", dtype={"tid": str}, low_memory=False)
cards = rd("cards.csv", dtype=str, keep_default_na=False).set_index("card_key")
ev["tid"] = ev["tid"].str.zfill(4); city = ev.set_index("tid")["city"]
for t in (pl, lc, m): t["tid"] = t["tid"].str.zfill(4)
print(f"{len(ev)} events, {len(pl):,} players, {len(lc):,} list rows, {len(m):,} matches, {len(cards):,} cards")

# --- players
key = ["tid", "tp_id"]
check(not pl.duplicated(key).any(), "each player appears once per event", int(pl.duplicated(key).sum()))
n = pl.groupby("tid").size()
off = [f"{city[t]} {n.get(t, 0)} vs {int(p)}" for t, p in zip(ev["tid"], ev["players"]) if n.get(t, 0) != p]
check(not off, "player rows match each event's stated attendance", "; ".join(off), note=True)
dup = pl[pl["placement"] > 0].duplicated(["tid", "placement"]).groupby(pl["tid"]).sum(); dup = dup[dup > 0]
check(dup.empty, "placements are unique within an event", dup.to_dict(), note=True)
d2 = pl[pl["day2"] == 1].groupby("tid").size(); tc = pl[pl["topcut"] == 1].groupby("tid").size().reindex(ev["tid"]).fillna(0).astype(int)
check(tc.between(8, 16).all(), "every event has a top cut of 8 to 16 players", {f"{city[t]} ({t})": int(v) for t, v in tc.items() if not 8 <= v <= 16})
bad = pl[(pl["topcut"] == 1) & (pl["day2"] == 0)]
check(bad.empty, "every top-cut player made Day 2", bad.groupby("tid").size().to_dict())
worst_tc = pl[pl["topcut"] == 1].groupby("tid")["placement"].max()
check((worst_tc <= tc.reindex(worst_tc.index)).all(), "top-cut players hold the top placements", worst_tc[worst_tc > tc.reindex(worst_tc.index)].to_dict())
x = pl[pl["day2"] == 1].groupby("tid")["placement"].max(); gap = {city[t]: (int(x[t]), int(d2[t])) for t in x.index if x[t] != d2[t]}
check(not gap, "Day 2 players hold the top placements (worst placement, Day 2 count)", gap, note=True)
check(pl["player_id"].notna().all(), "every player has a player id", int(pl["player_id"].isna().sum()))
dd = pl[pl["player_id"].notna()].duplicated(["tid", "player_id"]).sum()
check(dd == 0, "no player id appears twice at one event", int(dd))
pts = pl["wins"] * 3 + pl["ties"]
check((pts == pl["points"]).mean() > 0.999, "points = 3 x wins + ties", f"{int((pts != pl['points']).sum())} rows differ", note=True)

# --- lists
lc["uid"] = lc["tid"] + ":" + lc["tp_id"].astype(str); pl["uid"] = pl["tid"] + ":" + pl["tp_id"].astype(str)
size = lc.groupby("uid")["count"].sum(); b = size[size != 60]
check(b.empty, "every list has 60 cards", f"{len(b)} lists: {b.head(8).to_dict()}")
by = lc[~lc["name"].isin(BASIC_E)].groupby(["uid", "name"])["count"].sum(); b = by[by > 4]
check(b.empty, "no more than 4 copies of a card (basic Energy aside)", f"{len(b)}: {b.head(8).to_dict()}")
ace = set(cards.index[cards["subtypes"].str.contains("ACE SPEC")]); a = lc[lc["card_key"].isin(ace)].groupby("uid")["count"].sum()
check((a <= 1).all(), "at most one ACE SPEC per list", f"{int((a > 1).sum())} lists: {a[a > 1].head(6).to_dict()}")
check(set(lc["uid"]) == set(pl.loc[pl["has_list"] == 1, "uid"]), "players flagged with a list have exactly the lists in list_cards")
check(set(lc["card_key"]) <= set(cards.index), "every card played is in the card table", sorted(set(lc["card_key"]) - set(cards.index))[:8])
dup = lc.duplicated(["uid", "cat", "set", "number"]).sum()
check(dup == 0, "a list names each print once", f"{int(dup)} repeated rows", note=True)

# --- matches against the standings
long = pd.concat([m[["tid", "round", "p1", "p2", "p1_deck", "result"]].set_axis(["tid", "round", "me", "opp", "deck", "result"], axis=1).assign(side="p1"),
                  m[["tid", "round", "p2", "p1", "p2_deck", "result"]].set_axis(["tid", "round", "me", "opp", "deck", "result"], axis=1).assign(side="p2")])
dup = long.duplicated(["tid", "round", "me"]).sum()
check(dup == 0, "a player plays once per round", int(dup))
check((m["p1"] != m["p2"]).all(), "nobody is paired with themselves")
print("     results:", m["result"].value_counts().to_dict())
long["w"] = long["result"] == long["side"]; long["t"] = long["result"] == "tie"; long["dl"] = long["result"] == "dl"
long["l"] = ~(long["w"] | long["t"])
rec = long.groupby(["tid", "me"])[["w", "l", "t", "dl"]].sum().rename_axis(key)
j = pl.set_index(key).join(rec, how="left").fillna({"w": 0, "l": 0, "t": 0, "dl": 0})
unk = set(map(tuple, long[["tid", "me"]].drop_duplicates().values)) - set(j.index)
check(not unk, "everyone in the pairings is in the standings", f"{len(unk)}")
dw, dl_, dt = j["wins"] - j["w"], j["losses"] - j["l"], j["ties"] - j["t"]
check(((dw >= 0) & (dw <= 3)).mean() > 0.995, "standings wins = pairing wins + byes", f"{int(((dw < 0) | (dw > 3)).sum())} players outside 0-3 byes; by event {((dw < 0) | (dw > 3)).groupby('tid').sum().loc[lambda s: s > 0].to_dict()}", note=True)
check((dt == 0).mean() > 0.995, "ties agree", f"{int((dt != 0).sum())} players", note=True)
check((dl_ == 0).mean() > 0.98, "losses agree", f"{int((dl_ != 0).sum())} players; {dl_[dl_ != 0].value_counts().head(5).to_dict()}", note=True)
z = long.merge(pl[key + ["deck_id"]].rename(columns={"tp_id": "me"}), on=["tid", "me"], how="left")
bad = (z["deck"].fillna("") != z["deck_id"].fillna(""))
check(bad.mean() < 0.0005, "decks in the pairings agree with the standings", f"{int(bad.sum())} of {len(z):,} rows", note=True)
rounds = m.groupby("tid")["round"].agg(["min", "max", "nunique"]); g = rounds[(rounds["min"] != 1) | (rounds["max"] != rounds["nunique"])]
check(g.empty, "no round is missing", g.to_dict("index"))

# --- Japan
jl = rd("jp_lists.csv"); jc = rd("jp_list_cards.csv", dtype={"number": str}, low_memory=False)
print(f"{len(jl):,} Japanese lists, {len(jc):,} rows; City Leagues {jl.loc[jl['kind'] == 'cityleague', 'date'].min()} to {jl.loc[jl['kind'] == 'cityleague', 'date'].max()}")
check(not jl["uid"].duplicated().any(), "each Japanese list appears once")
size = jc.groupby("uid")["count"].sum(); b = size[size != 60]
check(b.empty, "every Japanese list has 60 cards", f"{len(b)}: {b.head(8).to_dict()}")
check(set(jc["uid"]) == set(jl["uid"]), "Japanese lists and their cards line up")
by = jc[~jc["name"].isin(BASIC_E)].groupby(["uid", "name"])["count"].sum(); b = by[by > 4]
check(b.empty, "no more than 4 copies in Japanese lists", f"{len(b)}: {b.head(6).to_dict()}")
check(jl["deck"].notna().all(), "every Japanese list has an archetype", int(jl["deck"].isna().sum()), note=True)
cl = jl[jl["kind"] == "cityleague"]; per = cl.groupby("event").size()
eid = cl["uid"].str.split("-").str[0]
check((cl.groupby(eid).size() <= 16).all(), "at most 16 lists per City League", note=True)

# --- cards
check((cards["marks"] != "").all(), "every card has a regulation mark", cards.index[cards["marks"] == ""].tolist())
c = cards[(cards["cat"] == "energy") != cards["name"].str.contains("Energy")]; c = c[~c["cat"].isin(["trainer"])]
check(c.empty, "Energy cards are filed as Energy", c.index.tolist()[:8])
nm = cards.reset_index(); nm = nm[(nm["cat"] != "pokemon")]
check(not nm["name"].duplicated().any(), "one row per Trainer or Energy name", nm.loc[nm["name"].duplicated(), "name"].tolist()[:8])
print("FAILURES:", fails); sys.exit(1 if fails else 0)
