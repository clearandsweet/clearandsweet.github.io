"""Make-believe results on the real events, people and pairings, to check people.py: nobody gains from practice (or everyone gains a known amount),
but people keep a deck more often after a good event, exactly as they really do.   STUDY_ERA=fake0 (no effect) or fake1 (known decks +2 points)"""
import numpy as np, pandas as pd
STAY = [.189, .228, .275, .327, .429]      # share who keep their deck, by how the last event went (people.json)
def make(P, N, gain, seed):
    r = np.random.default_rng(seed); P = P.reset_index(drop=True).copy(); u = pd.Series(P.index.values, index=P.tid + ":" + P.tp_id.astype(str)); N = N.copy(); a = u.reindex(N.tid + ":" + N.a.astype(str)).values; b = u.reindex(N.tid + ":" + N.b.astype(str)).values; ok = ~(np.isnan(a) | np.isnan(b)); N = N[ok]; a = a[ok].astype(int); b = b[ok].astype(int)
    who = pd.factorize(P.player_id)[0]; skill = r.normal(0, .10, who.max() + 1); power = {d: r.normal(0, .025) for d in P.deck_id.dropna().unique()}; own = [dict() for _ in skill]; last = [None] * len(skill); deck = np.empty(len(P), object); y = np.zeros(len(N)); at = {t: np.where(N.tid.values == t)[0] for t in P.tid.unique()}; cut = [-.17, -.06, .04, .14]
    for t, ix in sorted(P.groupby("tid").groups.items()):
        ix = np.asarray(ix); real = P.deck_id.values[ix]; pool = real[pd.notna(real)]; new = r.choice(pool, len(ix)); s = np.zeros(len(ix)); here = {}
        for q, i in enumerate(ix):
            w = who[i]; l = last[w]; d = new[q]
            if l is not None and r.random() < (STAY[int(np.searchsorted(cut, l[1]))] - .06) / .94: d = l[0]
            elif own[w] and r.random() < .12: d = r.choice(list(own[w]))
            deck[i] = d; here[i] = q; s[q] = skill[w] + r.normal(0, .035) + (gain if d in own[w] else 0) + power[d]
        m = at[t]; sa = s[[here[i] for i in a[m]]]; sb = s[[here[i] for i in b[m]]]; y[m] = r.random(len(m)) < np.clip(.5 + sa - sb, .03, .97)
        tot = np.zeros(len(P)); n = np.zeros(len(P)); np.add.at(tot, a[m], y[m] - .5); np.add.at(tot, b[m], .5 - y[m]); np.add.at(n, a[m], 1); np.add.at(n, b[m], 1)
        for i in ix: w = who[i]; own[w][deck[i]] = 1; last[w] = (deck[i], tot[i] / max(n[i], 1))
    P["deck_id"] = deck; N["y"] = y; N["da"] = deck[a]; N["db"] = deck[b]; return P, N
