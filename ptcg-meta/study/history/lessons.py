"""Do the lessons last?  The study's list lessons in three seasons that share few cards, with the April 2025 and April 2026 rotations as borders.
"same person": everyone compared only with themselves inside one season.  usage: STUDY_ERA=all python lessons.py   (after STUDY_ERA=all python tables.py)"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import *
t = time.time(); P, cid, X, job, info = lists(); X = X.tocsr(); ace, en = flags(job, info); o = P.tid.astype(int).values; era = np.where(o <= 24, 0, np.where(o <= 61, 1, 2)); NAME = ["September 2024 to March 2025", "April 2025 to April 2026", "Since the April 2026 rotation"]; top = strong(P); Z0 = pilot_controls(P)
has = [e for e in range(3) if (era == e).sum() > 500]; M = {e: (era == e).astype(float) for e in has}; Z = np.c_[tuple(Z0 * M[e][:, None] for e in has)]; g = person(P) * 3 + era; g = pd.factorize(g)[0]; f = lambda b, s: f"{100 * b:+.2f} ± {100 * s:.2f}"
cnt = lambda m: np.asarray(X[:, m].sum(1)).ravel(); J = lambda *k: cnt(np.isin(job, k)); F = {"one more four-of": np.asarray((X == 4).sum(1)).ravel(), "one more different card": np.asarray((X > 0).sum(1)).ravel(), "one card further from the usual list": away(P, X), "one more single copy (no Energy, no ACE SPEC)": np.asarray((X[:, ~en & ~ace] == 1).sum(1)).ravel(),
     "one more card that finds Pokémon": J("find_pokemon"), "one more draw card": J("draw"), "one more card that finds other cards": J("find_supporter"), "one more disruption card": J("disrupt"), "one more gust card": J("gust"), "one more recovery card": J("recover"), "one more Energy": J("basic_energy", "special_energy"), "one more Rare Candy or other evolution card": J("evolve"), "one more Stage 2 Pokémon": J("stage2"), "one more Stage 1 Pokémon": J("stage1"), "one more Basic Pokémon": J("basic_poke"), "one more healing or protection card": J("protect"), "one more damage card": J("damage"), "one more switching card": J("switch"), "one more Energy accelerator": J("accel")}
R = {"seasons": [NAME[e] for e in has], "lists": [int(M[e].sum()) for e in has], "people": [int(P.player_id[era == e].nunique()) for e in has], "events": [int(P.tid[era == e].nunique()) for e in has], "lessons": {}}; print(R["seasons"], R["lists"], R["events"])
slots = [np.asarray(X[era == e].sum(0)).ravel() * (job != "basic_energy") for e in has]; R["shared"] = [[float(a_[b_ > 0].sum() / a_.sum()) for b_ in slots] for a_ in slots]; print("share of a season's cards (without basic Energy) that also appear in each season:", np.round(R["shared"], 2).tolist())
for n, v in F.items():
    v = np.asarray(v, float); V = np.c_[tuple(v * M[e] for e in has)]; a, sa = solve(*pieces(P, np.c_[V, Z])); b, sb = themselves(P, V, g); c, sc = solve(*pieces(P, np.c_[V * top[:, None], V * ~top[:, None], np.c_[tuple(M[e] * top for e in has)], Z])); k = len(has)
    R["lessons"][n] = dict(across=[[x, y] for x, y in zip(a[:k], sa[:k])], same=[[x, y] for x, y in zip(b, sb)], strongest=[[x, y] for x, y in zip(c[:k], sc[:k])]); print(f"{n:46s} same person: " + "  ".join(f(x, y) for x, y in zip(b, sb)) + "   | across: " + "  ".join(f(x, y) for x, y in zip(a[:k], sa[:k])))
print(round(time.time() - t, 1), "s")
# --- rules learned in one season, used to grade the lists of another -------------------------------------------------
import grader as G
s = G.prepare(); R["transfer"] = {}
for a in has:
    beta, _ = G.fit(s, era == a, s.o[era == a].max()); q = s.F @ beta; V = np.c_[tuple(q * M[e] for e in has)]; b, sb = themselves(P, V, g); c, sc = solve(*pieces(P, np.c_[V, Z])); sd = [float(q[era == e].std()) for e in has]; R["transfer"][NAME[a]] = dict(rules=[[n, float(x)] for n, x in zip(s.names, beta)], same=[[x, y] for x, y in zip(b, sb)], across=[[x, y] for x, y in zip(c, sc)], sd=sd); print(f"rules from {NAME[a]:22s} graded on: " + "  ".join(f"{NAME[e]}: same person {b[i]:+.2f} ± {sb[i]:.2f}, across {c[i]:+.2f} ± {sc[i]:.2f}, one step = {100 * sd[i] * c[i]:.1f} points" for i, e in enumerate(has)))
save_json("lessons", R); print(round(time.time() - t, 1), "s")
