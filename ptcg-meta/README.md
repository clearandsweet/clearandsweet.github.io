# H Rotation Meta Ledger

A statistical study of the current Pokémon TCG Standard format (data through 22 December 2026) and of how the coming
rotation of **H-mark** cards (and the arrival of **K-mark** cards) changes it.

Open `index.html` for the report. Everything in it is generated from the data and scripts in this folder.

## What's here

| Path | Contents |
|---|---|
| `index.html` | The report: metagame, rotation, Budew / item lock, support play-down, Advantage stat, damage value, Japan preview, card inventory, next-step methods and eye-test questions. |
| `data/processed/` | Tidy tables built from the scrape (gzipped CSV). `players` = every player at every event with record, Day 2 and top-cut flags and archetype; `list_cards` = every card in every published list; `matches` = every round's pairing and result with both decks; `cards` = every card seen, with regulation marks of all its prints, post-rotation legality, HP, types, Weakness, evolution line and Ability/attack names; `decks` = every archetype's name, family and Pokémon icons; `jp_*` = Japanese lists. A player id (`tp_id`) is only unique together with its event (`tid`). |
| `data/out/` | Analysis outputs (one CSV/JSON per table in the report, plus extras such as matchup matrices, per-archetype card usage, per-list rotation counts and simulation rows). |
| `data/history/` | The same tables for the 61 events from September 2024 to April 2026 (`events`, `players`, `matches`, `list_cards`, `cards`). `card_key` is the same as in `data/processed`, so a card can be followed through both. Only the deckbuilding study and the check of the rotation forecast use them. |
| `scripts/` | The full pipeline. All model assumptions live in `scripts/model_config.py`; the report page is `scripts/report_template.html` filled by `build_report.py`. |
| `study/` | The deckbuilding study: what the tables say about building and choosing decks, a list grader, tech-card prices, predictions locked before each major, and the page that shows it (`study/site/index.html`). It has its own [README](study/README.md). |
| `data/cards/` | `limitless_cache.json.gz` (every card page: regulation mark, text, all international and Japanese prints), `jp_print_marks.json` (marks of every Japanese Mega-era reprint of a rotating card), `sets_en.json` / `en_codes.json` (English sets). The card text itself (`<set>.json`) is downloaded by `fetch_card_text.py`. |

## Data sources

* **Limitless Labs** (`labs.limitlesstcg.com`, via its JSON API at `mew.limitlesstcg.com/labs/data/tcg/…`): standings, Day 2 / top-cut flags, pairings for every round, and the full decklist of every player at each Regional, International, Special Event and Worlds from Prague (Apr 2026) to Las Vegas (Dec 2026). `data/history` goes back to Baltimore (Sep 2024).
* **Limitless TCG** (`limitlesstcg.com`): card pages with every international and Japanese print (used for regulation marks and reprint legality); Champions League Aichi, Japan Championships 2026, Champions League Yokohama and Champions League Chiba top lists; the top 16 of every Japanese City League from 26 Sep to 22 Dec 2026 (754 events; none were held from 16 Nov to 4 Dec). The Japan section compares the City Leagues since Aura Seeker turned up in lists (5 Dec) with the ones before.
* **pokemon-tcg-data** (GitHub): structured card text (HP, types, attacks, abilities, Weakness, retreat) through Delta Reign. Cards it lacks are read from their Limitless page.
* **Trainer Hill**: archetype counts across in-person and online events, used as a cross-check (one snapshot, 8 Oct 2026).

## Format windows

| Window | Events |
|---|---|
| `CUR` (current format) | São Paulo (LAIC), Stuttgart, Las Vegas: Delta Reign legal (an event joins once 15%+ of its lists play the newest set) |
| `S27` | Baltimore, Brisbane, Frankfurt, Recife, Louisville, Nice, Puebla, Gdańsk, Buenos Aires (2027 season before Delta Reign) |
| `WORLDS` | World Championship 2026, San Francisco |
| `CRI` | Turin, NAIC 2026 |
| `POR` | Prague → Indianapolis (first events after the G rotation) |

## Rotation logic

A card rotates if **none** of its functional prints (Limitless groups identical-text reprints) has an I, J or K mark.
Basic Energy never rotates. Every Japanese Mega-era reprint of a rotating card was checked as well. All of them,
including the December 2025 "Starter Decks 100 Battle Collection" reprints, are H, so there is no reprint lifeline in
either region as of 22 Dec 2026. No K-mark card has been revealed yet: Japan's newest set, Aura Seeker (M7), and English
Delta Reign (Storm Emeralda) are both J, and so are the four cards shown from Japan's next set (MEGA x MEGA Parade,
reported for 19 Feb 2027). No rotation date is announced. In 2026 the G mark left on 23 January in Japan and on 10 April
elsewhere.

Different cards can share a name (Dunsparce, Annihilape, Alakazam…). Legality and stats are kept per card (`card_key`);
tables with one row per name use the version most lists play, and an Ability is only credited to the version that has it.

## Rebuilding

Needs Python 3.10+ with numpy, pandas, scipy and statsmodels. Works on Windows, macOS and Linux (keep the `-X utf8`).

```bash
python -X utf8 scripts/fetch_card_text.py data      # once: downloads the card text (not kept in the repository)
python -X utf8 scripts/run_all.py                   # about 4 minutes: tables, checks, every analysis, index.html
```

It unpacks the gzipped tables, merges in new downloads (below), checks the result (`validate.py`), runs the analyses
(steps that don't depend on each other run at the same time) and packs the tables again. Each step's printout is in
`data/out/<step>.log`.

To add new results first, run these from this folder. All of them can be stopped and started again:

```bash
python -X utf8 scripts/fetch_card_text.py data                         # again when a new set is out
python -X utf8 scripts/labs_meta.py data/labs                          # which events Limitless Labs has
python -X utf8 scripts/labs_scrape.py data/labs 0084 0085              # standings, pairings and lists of new events
python -X utf8 scripts/jp_scrape.py data/jp 2026-12-20 none data/processed/jp_lists.csv.gz   # City Leagues since a date (or major ids instead of none)
python -X utf8 scripts/limitless_cards.py data data/processed/cards.csv.gz   # pages of new cards; re-checks rotating cards for new reprints
python -X utf8 scripts/run_all.py
python -X utf8 scripts/jp_reprint_marks.py data                        # marks of Japanese reprints of rotating cards (needs the new tables)
python -X utf8 scripts/run_all.py                                      # once more if that step found something new
```

The saved tables are always carried over, so the raw downloads (`data/labs`, `data/jp`) can be deleted afterwards. An event
counts as the current format once 15%+ of its lists play the newest set: when a new set becomes legal, change `NEW_SET`
and the window names at the top of `meta_analysis.py`.

## Calibration from results (round 2)

* `features.py` builds every list's per-game resource vector (draw, search, recovery, acceleration, retreat, gust,
  disruption, item lock, evolution tempo, damage, healing, costs) from simulated engine uses and decomposed Trainers
  (`TRAINER_COMPONENTS` in `model_config.py`).
* `regress.py`: stage 1 estimates the win-rate and Day 2 change per extra copy of each common card within its archetype
  (archetype × format and event fixed effects, leave-one-event-out pilot skill, player-clustered SEs, collinear
  evolution lines merged). Stage 2 explains those per-copy effects by what one more copy adds (Supporters net of the
  Supporter they displace; engines via simulated marginal uses), with a ±4 CE prior around the hand-set weights
  (`FIT_PRIOR_CE`).
  Output: `data/out/ce_weights_fitted.csv`, `card_value_per_copy.csv`.
* `cardcount.py`: copy-count effects (e.g. 3 vs 4 Teal Mask) inside every archetype with Benjamini-Hochberg q-values
  → `card_count_effects.csv`.
* `dimret.py`: simulated uses at 1–4 copies of each engine in real lists → `engine_copy_curves.csv`.
* `tcgl_logs.py`: parser for TCG Live battle logs (drop `.txt` exports in `data/logs/`) to calibrate the simulations.
  Trainer Hill exposes no public battle-log data (its Battle Journal / Battle Journal+ are personal, login-gated trackers).

"Uses per game" for an engine counts every copy in the list together; the copy curves give the per-copy split.

## Card and Deck Power (round 3)

* `ce_cv.py`: leave-one-card-out test of the stage-2 fit under different prior strengths (hand-set only, τ grid,
  data-only) → `ce_cv.csv`; the cards that set each data-only weight → `ce_weight_drivers.csv`.
  For "one more copy", the published fit (±4 CE) beats guessing the average by about 7% on both win rate and Day 2. The
  data-only weights do so only on win rate; the hand-set weights don't. ±4 is the widest prior tested.
* `power.py`: for every list and every card, per game:
  * **Effect**: resource units from Abilities, Trainers and a few special Energy × CE weights (hand-set, fitted, data-only).
  * **Prizes taken**: attack share × attacks per game × Prizes per attack, measured against 1,500 real lists of the
    same format (Active with Weakness/Resistance, best gust target, spread and snipe KOs).
  * **Prizes given up**: the format's attack pool hitting the card as the Active, as the best gust target, or with
    spread, plus self-KOs. One KO per copy, at most 6 per deck. Prize progress is scaled so the average deck takes
    `PRIZES_TAKEN_PER_GAME` = 4.5 Prizes.
  * **Power = Effect + 15 × (Prizes taken − Prizes given up)**. Damage and healing effects use the same rate.
  Outputs `power_lists.csv.gz` (per list), `power_prizes_per_attack.csv`, `power_meta.json`. The per-card-per-list
  table (`power_cards_all.csv.gz`, ~33 MB) is regenerated by the script and not committed.
* `power_eval.py`: archetype tables (`power_archetypes_CUR.csv`, `power_archetypes_all.csv`), card table
  (`power_cards_CUR.csv`) and the validation: archetype × format means against non-mirror win rate and Day 2 rate,
  leave-one-archetype-out → `power_validation.csv`. The CE-per-Prize rate (15) is picked on this test from
  3/6/10/15/20 (it was 10 until December; 15 and 20 score almost the same).
  Hand-set weights win the deck-level test; fitted and data-only weights do worse than guessing the average.

## Event breakdown (round 4)

* `event_compare.py DATADIR [FOCUS_TID|latest|all] [FAMILY]` compares one event with the rest of its format window:
  family and archetype shares at each stage (field, Day 2, top 64, top 16, top 8), top-64 observed vs expected from
  field share (binomial test per event; rate-ratio test against the other events), the family's share of the top 64
  by match points after every Swiss round, its matchups (actual win rate vs the other events' matchups re-weighted to
  this event's opponent mix), pilot skill from players' other events, and list changes in the main archetype.
  Outputs `event_*.csv` and `event_compare.json` for the newest event; with `all` it also writes `data/out/event/<tid>/`
  for every event in the current window, which the report's event selector reads. `run_all.py` runs it with `all`.

## Changes on 22 December 2026

**Added**
* 516 Japanese City Leagues (9 Oct–15 Nov and 10–22 Dec): 754 events and 12,003 Japanese lists in all, up from 3,844.
  No Masters event has been played outside Japan since Las Vegas (4–6 Dec).
* Limitless Labs' current names for 49 decks at the six events before Puebla (no share moves by more than 0.1 points), and
  two player ids it merged.
* A before/since comparison for Aura Seeker (`jp_trend_*.csv`), `run_all.py`, `fetch_card_text.py` and `validate.py`.

**Corrected**
* Cards that share a name were mixed up: 73 Pokémon took HP, type or legality from a version other than the most-played
  one. The damage table marked Greninja ex, Dipplin and Hydreigon ex as surviving the rotation; they rotate.
* Dunsparce and Annihilape without the Ability were credited with it. With that fixed, the fit priced one retreat Energy
  saved at 0.01 CE, not 0.34 (both with the old ±1 CE prior).
* An evolved Pokémon's timing now depends only on its own earlier stages. Kadabra and Alakazam come out at 0.3–0.4 more
  uses per game.
* Deck Power after these fixes, at the old 10 CE per Prize: Dragapult 93.5 → 90.3, Dragapult Dudunsparce 93.4 → 89.5, Greninja 55.0 → 57.8, Alakazam
  Dudunsparce 94.1 → 96.8, other current decks 1.6 or less. Shares, win rates and rotation tiers of current decks don't
  change.
* Average copies of core cards could exceed 4 (Dreepy 4.7). Play-in rounds were counted as Day 2 at 19 events. City
  Leagues with the same title were counted as one event.
* The regression's event controls overlapped with its format controls, which could make the standard errors unreliable.
* The page said the fitted prices predict "one more copy" best. With the old ±1 CE prior they did worse than guessing the average.

**Model settings changed (23 December)**
* 1 Prize = 15 CE instead of 10 (`PRIZE_TO_CE`): the whole-deck test improves from 9.2% to 11.0% on win rate and from 7.4%
  to 8.7% on Day 2. Damage and healing scale with it. Deck Power rises for decks that win the Prize race: Dragapult is now
  104.1, Dragapult Blaziken 115.2, Grimmsnarl Froslass 103.4, Alakazam Dudunsparce 102.9.
* The fitted prices use a ±4 CE prior instead of ±1 (`FIT_PRIOR_CE`): better than guessing the average for one more copy,
  where the old fit was worse. Several fitted prices are now negative (retreat, acceleration, recovery, evolution tempo):
  they describe one more copy at the counts people already play. Deck Power uses the hand-set prices, not these.

**Left as is**
* `data/out/ce_fit_cardlevel.csv` is left over from October; the current files are `ce_fit_cardlevel_wr.csv` and `_d2.csv`.

**Rotation forecast changed (23 December)**
* The forecast of the field after the rotation now follows what happened at the last two (April 2025 and April 2026, 11,442
  lists from before them): a deck that loses a named Pokémon or 15+ cards is gone, and a deck keeps more of its players the
  fewer cards it loses. Tested on both, it puts 36% and 46% of the field in the wrong place where the old one put 46% and
  61%. Even so, a third of the field after each rotation was decks that had hardly been played before, and no forecast can name those.
  The numbers are in `data/out/post_rotation_projection_CUR.csv`, the test in `study/history/rotation.py`.

## Units

* **CE (card-equivalent)**: the value of drawing one random card. One price list (`CE` in `model_config.py`) prices
  every Ability, attack effect and Trainer: count what the card does in units (cards drawn or searched, extra
  attachments, Energy that didn't come from hand, retreat Energy saved, gusts, opposing cards or Energy removed,
  damage and healing, Prizes), multiply by the price, subtract the costs the text imposes (discards, your hand
  shuffled away, Energy lost, a turn that ends without an attack). 1 Prize = 15 CE everywhere (picked by
  cross-validation in `power_eval.py`); damage and healing count at the ~60% of progress that turns into KOs, so
  100 HP ≈ 6.4 CE. Trainer units and how they were read from the card text are in `TRAINER_COMPONENTS` /
  `TRAINER_NOTES`; play conditions (Unfair Stamp after a KO, Briar at 2 Prizes…) lower plays per game through
  `TRAINER_PLAYABLE`, not the value of a play.
* **Win rate**: ties count as ⅓ of a win; non-mirror unless stated.
* **Day 2 lift**: archetype Day 2 rate ÷ field Day 2 rate. The "shrunk" version adds 30 pseudo-players at the field rate.
