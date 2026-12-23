"""Shared paths, card jobs and the exact match-level regression used by every question in this folder."""
import os, sys, json, pickle, re
import numpy as np, pandas as pd, scipy.sparse as sp
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, "..", "data"); ERA = os.environ.get("STUDY_ERA", "")      # STUDY_ERA=all: the current events plus the older ones in data/history
CACHE = os.path.join(HERE, "cache" + ("_" + ERA if ERA else "")); OUT = os.path.join(HERE, "out" + ("_" + ERA if ERA else ""))
os.makedirs(CACHE, exist_ok=True); os.makedirs(OUT, exist_ok=True)
def pk(name): return os.path.join(CACHE, name + ".pkl")
def load(name): return pd.read_pickle(pk(name))
def save_json(name, obj):
    f = lambda x: float(x) if isinstance(x, (np.floating,)) else int(x) if isinstance(x, (np.integer,)) else x.tolist() if isinstance(x, np.ndarray) else str(x)
    json.dump(obj, open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8"), default=f, ensure_ascii=False, indent=1)

# ---- one job per card -------------------------------------------------------------------------------------------
JOB = {}
def _put(job, *names):
    for n in names: JOB[n] = job
_put("draw", "Lillie's Determination", "Judge", "Team Rocket's Ariana", "Gwynn", "Team Rocket's Archer", "Surfer", "Harlequin", "Carmine", "Explorer's Guidance", "Morty's Conviction", "N's Plan", "Naveen", "Lucian", "Team Rocket's Factory", "Lucky Helmet", "Roto-Stick", "Academy at Night", "Prism Tower", "Mystery Garden", "Canari")
_put("find_pokemon", "Poké Pad", "Ultra Ball", "Buddy-Buddy Poffin", "Bug Catching Set", "Fighting Gong", "Dusk Ball", "Mega Signal", "Hop's Bag", "Tera Orb", "Secret Box", "Precious Trolley", "Transformation Tome", "Area Zero Underdepths", "Lumiose City", "Spikemuth Gym")
_put("find_supporter", "Hilda", "Dawn", "Team Rocket's Petrel", "Cyrano", "Ciphermaniac's Codebreaking", "Team Rocket's Proton", "Brock's Scouting", "Ethan's Adventure", "Colress's Tenacity", "Pokégear 3.0", "Team Rocket's Transceiver", "Larry's Skill", "Energy Search")
_put("gust", "Boss's Orders", "Team Rocket's Giovanni", "Prime Catcher", "Pokémon Catcher")
_put("recover", "Night Stretcher", "Lana's Aid", "Sacred Ash", "Energy Recycler", "Energy Retrieval", "Miracle Headset", "Max Rod", "Tarragon")
_put("accel", "Crispin", "Energy Switch", "Wondrous Patch", "N's PP Up", "Rosa's Encouragement", "Glass Trumpet", "Janine's Secret Art", "Powerglass", "Hassel", "Legendary Pyroduct", "Counter Gain", "Sparkling Crystal", "Brilliant Blender", "Dark Bell")
_put("switch", "Air Balloon", "Switch", "N's Castle", "Kieran", "Scoop Up Cyclone", "AZ's Tranquility", "Surfing Beach", "Strange Timepiece")
_put("disrupt", "Crushing Hammer", "Special Red Card", "Enhanced Hammer", "Xerosic's Machinations", "Eri", "Handheld Fan", "Nighttime Mine", "Team Rocket's Watchtower", "Jamming Tower", "Unfair Stamp", "Tool Scrapper", "Ruffian", "Hand Trimmer", "Acerola's Mischief", "Community Center", "Team Rocket's Venture Bomb", "Blowtorch", "Redeemable Ticket")
_put("damage", "Risky Ruins", "Premium Power Pro", "Brave Bangle", "Binding Mochi", "Gravity Mountain", "Black Belt's Training", "Maximum Belt", "Gladion's Final Battle", "Hop's Choice Band", "Postwick", "Punk Helmet", "Lillie's Pearl", "Briar")
_put("protect", "Battle Cage", "Jumbo Ice Cream", "Wally's Compassion", "Hero's Cape", "Cynthia's Power Weight", "Pokémon Center Lady", "Bianca's Devotion", "Super Potion", "Tasty Rice Ball", "Full Metal Lab")
_put("evolve", "Rare Candy", "Forest of Vitality", "Salvatore", "Grand Tree", "Festival Grounds")
if ERA == "all":      # Trainers that left the format before April 2026
    sys.path.insert(0, os.path.join(HERE, "history")); from roles import OLD
    for _j, _n in OLD.items(): _put(_j, *[x for x in _n.split("|") if x not in JOB])
BASIC_ENERGY = re.compile(r"(Grass|Psychic|Darkness|Fire|Fighting|Metal|Water|Lightning) Energy")
def raw():
    """Players, their cards, card facts, events (oldest first, with their format) and every match seen from both sides."""
    txt = {"tid": str}; P = pd.read_csv(DATA + "/processed/players.csv.gz", dtype=txt); L = pd.read_csv(DATA + "/processed/list_cards.csv.gz", dtype={"tid": str, "number": str}); C = pd.read_csv(DATA + "/processed/cards.csv.gz", dtype={"number": str}); W = pd.read_csv(DATA + "/out/events_windows.csv", dtype=txt); M = pd.read_csv(DATA + "/out/player_matches_long.csv.gz", dtype=txt)
    if ERA == "results" or ERA[:4] == "fake":      # all events, results only: everyone with a known deck counts, lists are left out
        sys.path.insert(0, os.path.join(HERE, "history")); import results; Q, N = results.get()
        if ERA[-1:] == "r": Q, N = Q[Q.tid >= "0062"], N[N.tid >= "0062"]      # as if only the 22 newest events existed
        if ERA != "results": import fake; Q, N = fake.make(Q, N, .02 * int(ERA[4]), 7 + int(ERA[4]))
        Q = Q.assign(has_list=Q.deck_id.notna() * 1); ev = Q.drop_duplicates("tid").sort_values("tid")[["tid", "window", "date"]]; f = lambda a, b, y: pd.DataFrame(dict(tid=N.tid, round=N["round"], player=N[a], opp=N[b], deck=N["d" + a], opp_deck=N["d" + b], w=(y == 1) * 1, l=(y == 0) * 1, t=(y == .5) * 1, result=np.where(N.y == .5, "tie", np.where(N.y == 1, "p1", "p2")), window=N.window)); return Q, L.iloc[:0], C, ev, pd.concat([f("a", "b", N.y), f("b", "a", 1 - N.y)], ignore_index=True)
    if ERA != "all": return P, L, C, W, M
    h = lambda n: next(f for f in (DATA + "/history/" + q + n + ".csv.gz" for q in ("", "part_")) if os.path.exists(f)); H = {n: pd.read_csv(h(n), dtype={"tid": str, "number": str}) for n in ("players", "list_cards", "cards", "events", "matches")}; m = H["matches"]; side = []
    for a, b in (("p1", "p2"), ("p2", "p1")): x = m[["tid", "round", a, b, a + "_deck", b + "_deck", "result"]].set_axis(["tid", "round", "player", "opp", "deck", "opp_deck", "result"], axis=1); side.append(x.assign(w=(x.result == a) * 1, l=((x.result == b) | (x.result == "dl")) * 1, t=(x.result == "tie") * 1))
    old = pd.concat(side, ignore_index=True).merge(H["events"][["tid", "window"]], on="tid"); C = pd.concat([C, H["cards"][~H["cards"].card_key.isin(C.card_key)]], ignore_index=True); return tuple(pd.concat([a, b], ignore_index=True) for a, b in ((H["players"], P), (H["list_cards"], L))) + (C, pd.concat([H["events"], W], ignore_index=True), pd.concat([old, M], ignore_index=True))
def lists():
    """Players with a list, the card index, the list x card count matrix, each card's job, and card info."""
    P = load("P1").set_index("uid"); g = load("g"); g = g[g.uid.isin(P.index)]; C = load("C")
    key = C.drop_duplicates("card_key").set_index("card_key"); nm = C.drop_duplicates("name").set_index("name"); cid = pd.Index(sorted(g.cid.unique())); u = P.index
    X = sp.csr_matrix((g["count"].astype(float), (u.get_indexer(g.uid), cid.get_indexer(g.cid))), (len(u), len(cid))); job = []; info = []
    for c in cid:
        k = key.loc[c] if c in key.index and key["cat"][c] == "pokemon" else nm.loc[c]; st = str(k.subtypes)
        if k["cat"] == "pokemon": r = "stage2" if "Stage 2" in st else "stage1" if "Stage 1" in st else "basic_poke"
        elif k["cat"] == "energy": r = "basic_energy" if BASIC_ENERGY.fullmatch(c) else "special_energy"
        else: r = JOB.get(c, "other_trainer")
        job.append(r); info.append((k["name"] if "name" in k else c, k["cat"], st, k.hp))
    return P, cid, X, np.array(job), pd.DataFrame(info, columns=["name", "cat", "sub", "hp"], index=cid)
def pilot_controls(P):
    """Strength measured at the pilot's OTHER events, and how many events they played."""
    ne = P.groupby("player_id").tid.transform("nunique").values
    return np.c_[P.skill * 1.0, ne == 2, ne == 3, ne == 4, ne >= 5].astype(float)
def strong(P): return (P.oth.values > 0) & (P.skill.values > P.skill[P.oth > 0].quantile(.8))
def cells(P): return (P.tid + ":" + P.deck_id.astype(str)).values
def flags(job, info): return info["sub"].str.contains("ACE SPEC").values, np.isin(job, ["basic_energy", "special_energy"])

def away(P, X, least=20):
    """Cards away from the deck's average list at the last earlier event where at least `least` people played it (0 for everyone if there is none)."""
    o = P.order.values; deck = P.deck_id.values; out = np.zeros(len(P)); last = {}
    for e in sorted(np.unique(o)):
        here = [(d, np.where((o == e) & (deck == d))[0]) for d in np.unique(deck[o == e])]
        for d, ix in here:
            if d in last: out[ix] = np.abs(X[ix].toarray() - last[d]).sum(1) / 2
        for d, ix in here:
            if len(ix) >= least: last[d] = np.asarray(X[ix].mean(0)).ravel()
    return out
# ---- exact regression of match results on list features -----------------------------------------------------------
_E = None
def engine():
    global _E
    if _E is None: _E = pickle.load(open(pk("eng"), "rb"))
    return _E
def pieces(P, F):
    """Per-event information and score of features F (rows as in P).  Deck x event averages are removed; Swiss pairing is handled."""
    E = engine()["ev"]; pos = pd.Series(range(len(P)), index=P.index); I = []; S = []
    for b in E.values(): f = F[pos[b["uid"]].values]; f = f - f.mean(0); KF = b["K"] @ f; I.append(f.T @ KF); S.append(f.T @ b["q"])
    return np.array(I), np.array(S)
def solve(I, S, ridge=1e-9):
    """Estimate and standard error (the larger of the model's and a leave-one-event-out jackknife)."""
    A = I.sum(0); r = ridge * np.eye(len(A)) * np.trace(A) / len(A); b = np.linalg.solve(A + r, S.sum(0)); m = np.sqrt(np.diag(np.linalg.inv(A + r)))
    J = np.array([np.linalg.solve(A - i + r, S.sum(0) - s) for i, s in zip(I, S)]); n = len(J); return b, np.maximum(np.sqrt((n - 1) / n * ((J - J.mean(0)) ** 2).sum(0)), m)
def relative(I, S, w, extra=None):
    """Same, but with effects of the first len(w) features measured against their weighted average (cards must add to 60)."""
    p = len(w)
    def one(A, s):
        q = len(A); A = A + 1e-9 * np.trace(A) / q * np.eye(q); c = np.zeros((1 if extra is None else 1 + len(extra), q)); c[0, :p] = w
        for k, e in enumerate(extra or []): c[k + 1, e:e + p] = w
        K = np.block([[A, c.T * 1e3], [c * 1e3, np.zeros((len(c),) * 2)]]); return np.linalg.solve(K, np.r_[s, np.zeros(len(c))])[:p]
    keep = [i for i in range(len(I)) if np.abs(I[i][:p, :p]).sum() > 0]; b = one(I.sum(0), S.sum(0)); J = np.array([one(I.sum(0) - I[i], S.sum(0) - S[i]) for i in keep]); n = len(J)
    return b, np.sqrt((n - 1) / n * ((J - J.mean(0)) ** 2).sum(0))

_Q = {}
def strength(P):
    """Each list's information weight and its result against the others on the same deck at the same event."""
    if "k" not in _Q: q = pd.concat([pd.DataFrame(dict(q=b["q"], k=np.diag(b["K"])), index=b["uid"]) for b in engine()["ev"].values()]).reindex(P.index); _Q["k"] = np.where(q.k > 1e-3, q.k, 0); _Q["y"] = np.where(q.k > 1e-3, q.q / q.k.clip(1e-3), 0)
    return _Q["k"], _Q["y"]
def person(P): return pd.factorize(P.player_id)[0]
def person_deck(P): return pd.factorize(P.player_id.astype(str) + ":" + P.deck_id.astype(str))[0]
def person_pieces(P, F, group=None):
    """Each person (or person and deck) compared only with themselves: the exact match model, with everyone's own average of each feature as a control, separately by how often they were seen.
    method_check.py plants known effects in the real matches and shows that this returns them.  The first columns are F, the rest are controls."""
    g = person(P) if group is None else group; k, _ = strength(P); F = np.asarray(F, float); F = F[:, None] if F.ndim == 1 else F; F = F - pd.DataFrame(F).groupby(cells(P)).transform("mean").values; m = g.max() + 1; T = np.maximum(np.bincount(g, k, m), 1e-12); n = np.bincount(g, k > 0, m)[g]
    mine = np.stack([(np.bincount(g, k * F[:, j], m) / T)[g] for j in range(F.shape[1])], 1); return pieces(P, np.concatenate([F] + [mine * ((n >= lo) & (n <= hi))[:, None] for lo, hi in ((1, 1), (2, 2), (3, 4), (5, 99))] + [np.c_[n == 2, n == 3, n == 4, n >= 5].astype(float)], 1))
def themselves(P, F, group=None):
    p = 1 if np.ndim(F) == 1 else F.shape[1]; b, s = solve(*person_pieces(P, F, group)); return b[:p], s[:p]
def same_person(P, v, group=None):
    """Effect of one feature, its standard error, and the number of people seen more than once."""
    g = person(P) if group is None else group; b, s = themselves(P, np.asarray(v, float), g); return float(b[0]), float(s[0]), int((np.bincount(g, strength(P)[0] > 0) > 1).sum())
