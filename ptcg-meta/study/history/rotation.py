"""Two rotations that really happened, as a test of the project's rotation forecast (scripts/rotation_analysis.py): sort the decks with what was known on the day, then look at the next events.
usage: STUDY_ERA=results python rotation.py      needs build.py (or `build.py part`)"""
import glob, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import *
import cards as K, results
SETS = "SVI PAL OBF MEW PAR PAF TEF TWM SFA SCR SSP PRE JTG DRI BLK WHT MEG PFL ASC POR CRI".split(); H = os.path.join(DATA, "history")
CASE = {"2026": dict(before=("0058", "0061"), after=("0062", "0065"), out="FG", upto="POR", name="April 2026 (G mark left)"), "2025": dict(before=("0021", "0024"), after=("0025", "0028"), out="F", upto="JTG", name="April 2025 (F mark left)")}
def read(n): p = os.path.join(H, n + ".csv.gz"); p = p if os.path.exists(p) else os.path.join(H, "part_" + n + ".csv.gz"); return pd.read_csv(p, dtype={"tid": str, "number": str})
def stays(out, upto):
    """Is a card still playable: some print with a later mark that was already out."""
    late = set(SETS[SETS.index(upto) + 1:]); ok = set(); old = set()
    for (s, n), c in K.db.by_key.items():
        m = c.get("regulationMark"); k = K.key("pokemon", c["name"], s, n) if c.get("supertype") == "Pokémon" else c["name"]
        if m and m >= "F" and m not in out and s not in late: ok.add(k)
        old.add(k)
    return ok, old
def words(t): return re.sub(r"[^a-z' ]", " ", t.lower().replace("é", "e").replace("’", "'")).split()
def named(deck, names):
    """The Pokémon a deck is called after."""
    w = [x for x in words(deck) if len(x) > 2 and x not in ("mega", "the", "box", "team", "rocket's", "festival", "lead", "toolbox", "tera", "ancient", "future")]; return [n for n in names if any(x in words(n) for x in w)]
def run(y):
    c = CASE[y]; P = read("players"); L = read("list_cards"); a, b = c["before"]; L = L[(L.tid >= a) & (L.tid <= b)].copy(); ok, old = stays(c["out"], c["upto"]); L["key"] = np.where(L["cat"] == "pokemon", L.card_key, L.name); L["stay"] = L.key.isin(ok) | ((L["cat"] == "energy") & L.name.str.fullmatch(r"(Grass|Psychic|Darkness|Fire|Fighting|Metal|Water|Lightning) Energy")); L["uid"] = L.tid + ":" + L.tp_id.astype(str)
    A, _ = results.get(); A["uid"] = A.tid + ":" + A.tp_id.astype(str); A = A[A.deck_id.notna()]; pre, post = A[(A.tid >= a) & (A.tid <= b)], A[(A.tid >= c["after"][0]) & (A.tid <= c["after"][1])]; sb, sa = pre.deck_id.value_counts(normalize=True), post.deck_id.value_counts(normalize=True); d2 = lambda x: x.groupby("deck_id").day2.agg(["mean", "size"]); q = d2(pre); lift = ((q["mean"] * q["size"] + 30 * pre.day2.mean()) / (q["size"] + 30) / pre.day2.mean()).clip(.3, 2.5); nm = A.drop_duplicates("deck_id", keep="last").set_index("deck_id").deck_name
    L["deck"] = L.uid.map(A.set_index("uid").deck_id); n = L.groupby("deck").uid.nunique(); gone = L[~L.stay].groupby("deck")["count"].sum().reindex(n.index).fillna(0) / n; rows = []
    for d in sb.index:
        if d == "other" or n.get(d, 0) < 8: continue
        x = L[(L.deck == d) & (L["cat"] == "pokemon")].groupby("name").agg(c=("count", "sum"), stay=("stay", "max")); x["c"] /= n[d]; who = [w for w in named(nm[d], x.index) if x.c[w] >= .8]; who = sorted(who, key=lambda w: -x.c[w])[:2] if who else []; lost = [w for w in who if not x.stay[w]]
        t = "Dies" if who and len(lost) == len(who) else "Loses a partner" if lost else "Gutted (15+)" if gone[d] >= 15 else "Wounded (8-15)" if gone[d] >= 8 else "Intact (under 8)"; rows.append((d, nm[d], sb[d], sa.get(d, 0.), float(gone[d]), t, ", ".join(who), ", ".join(lost), float(lift.get(d, 1))))
    T = pd.DataFrame(rows, columns="deck name before after gone tier namesake lost lift".split()); alive = T.tier != "Dies"; T["naive"] = np.where(alive, T.before * T.lift, 0); T["naive"] /= T.naive.sum(); T["same"] = np.where(alive, T.before, 0) / T.before[alive].sum(); print("==", c["name"], "| lists", L.uid.nunique(), "| decks", len(T), "| of the field before", round(T.before.sum(), 2), "after", round(T.after.sum(), 2)); return T, sa, sb, nm, c
OUTSIDE = ("Dies", "Loses a partner", "Gutted (15+)")      # together these tiers kept 1% (2025) and 2% (2026) of their players
def survivors(share, gone, tier, b=.1):
    """The tested rule: decks that lose a named Pokémon or 15+ cards are gone; the others keep their share, times e^(-0.1 x cards lost).  Earlier results are left out on purpose: they made it worse both times."""
    q = np.where(pd.Series(tier).isin(OUTSIDE), 0, np.asarray(share, float) * np.exp(-b * np.asarray(gone, float))); return q / q.sum()
def error(q, t): r = (t.after / t.after.sum()).values; return [float(np.abs(np.asarray(q) - r).sum() / 2), float(pd.Series(np.asarray(q)).corr(pd.Series(r), method="spearman"))]      # share put on the wrong deck; rank agreement
if __name__ == "__main__":
    R = {}; both = []
    for y in ("2025", "2026"):
        T, sa, sb, nm, c = run(y); both.append(T.assign(y=y)); g = T.groupby("tier").agg(decks=("deck", "size"), before=("before", "sum"), after=("after", "sum"), gone=("gone", "mean")); g["kept"] = g.after / g.before; print(g.round(3).to_string()); al = T[~T.tier.isin(OUTSIDE)]; grew = np.log((al.after + .001) / (al.before + .001))
        fresh = sa[[d for d in sa.index if sb.get(d, 0) < .002 and d != "other"]]; tests = {"project (share x Day 2 lift)": error(T.naive, T), "same share as before": error(T.same, T), "tested rule": error(survivors(T.before, T.gone, T.tier), T), "tested rule x Day 2 lift": error((lambda q: q / q.sum())(survivors(T.before, T.gone, T.tier) * T.lift.values), T)}
        print("share on the wrong deck, rank agreement:", {k: [round(x, 2) for x in v] for k, v in tests.items()}); print("among survivors, growth goes with: cards kept", round(grew.corr(-al.gone, method="spearman"), 2), "| results before", round(grew.corr(al.lift, method="spearman"), 2)); print("new or under 0.2% before:", round(fresh.sum(), 3), [(nm[d], round(v, 3)) for d, v in fresh.head(8).items()])
        R[y] = dict(name=c["name"], lists=int(T.shape[0]), tiers=g.reset_index().to_dict("records"), decks=T.sort_values("before", ascending=False).head(40).to_dict("records"), tests=tests, new_share=float(fresh.sum()), new=[[nm[d], float(v)] for d, v in fresh.head(8).items()], top_after=[[nm[d], float(sb.get(d, 0)), float(v)] for d, v in sa.head(12).items()])
    A = pd.concat(both); b = pd.cut(A.gone, [-1, 5, 8, 10, 12, 15, 60], right=False, labels=["Under 5", "5 to 7", "8 or 9", "10 or 11", "12 to 14", "15 or more"]); t = A.groupby(b, observed=True).agg(decks=("deck", "size"), before=("before", "sum"), after=("after", "sum")); t["kept"] = t.after / t.before; t["kept_2025"], t["kept_2026"] = (A[A.y == y].groupby(b[A.y == y], observed=True)[["before", "after"]].sum().pipe(lambda d: d.after / d.before) for y in ("2025", "2026")); print(t.round(2).to_string()); R["by_cards_lost"] = t.reset_index().to_dict("records")
    # the next one: every current deck, with the project's own tiers
    N = pd.read_csv(os.path.join(DATA, "out", "archetype_survivability_CUR.csv")); N["tier"] = N.tier.str.replace(r"^Loses a partner.*", "Loses a partner", regex=True).replace({"Dies (namesake rotates)": "Dies", "Gutted (15+ cards rotate)": "Gutted (15+)", "Wounded (8-15 cards)": "Wounded (8-15)", "Intact (<8 cards)": "Intact (under 8)"}); N = N[N.avg_rotating_cards.notna() & (N.deck_id != "other")]; N["forecast"] = survivors(N.share, N.avg_rotating_cards, N.tier); g = N.groupby("tier").agg(decks=("name", "size"), share=("share", "sum")); print("today's field by tier:"); print(g.round(3).to_string()); F = N[N.forecast > 0].sort_values("forecast", ascending=False); print(F.head(14)[["name", "share", "avg_rotating_cards", "forecast"]].round(3).to_string(index=False))
    R["next"] = dict(tiers=g.reset_index().to_dict("records"), decks=F.head(20)[["deck_id", "name", "share", "avg_rotating_cards", "forecast"]].to_dict("records")); json.dump(R, open(os.path.join(OUT, "rotations.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=float)
