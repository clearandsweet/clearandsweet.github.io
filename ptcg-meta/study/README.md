# Deckbuilding study

What the tournament tables say about building and choosing decks, and tools that come out of it. Uses the processed tables in `../data`; nothing here is downloaded.

| step | file | what it does |
|---|---|---|
| 1 | `tables.py` | result of every match minus the matchup's usual result; pilot strength from other events; one exact regression block per event |
| 2 | `lists_study.py` | kinds of card, 1st to 4th copy, four-ofs, distance from the usual list, line thickness |
| 3 | `grader.py` | list grader, trained only on events before the one it grades |
| 4 | `copying.py` | whose list to copy, including Japan's winning lists |
| 5 | `spread.py` | how much pairing, pilot, deck and exact 60 matter |
| 6 | `techs.py` | tech cards: gain against the target, cost elsewhere, break-even share |
| 7 | `players.py` | deck choice, stick or switch, skill, ties, testing effort |
| 8 | `clinic.py` | `python clinic.py list.txt Dragapult` grades one list and suggests swaps |
| 9 | `builder.py` | tests the clinic's advice on events it had not seen, and builds the best list for each deck |
| 10 | `ledger.py` | locks predictions before an event (`lock NAME`) and scores them afterwards (`score NAME`) |
| 11 | `build_page.py` | puts the numbers into the page in `site/` |
| check | `method_check.py` | plants known effects in the real matches and shows that comparing people with themselves returns them |
| lab | `match_lab.json`, `lab.html` | summary of the simulated games; the simulator itself is kept outside this repository |

`python run_study.py` runs steps 1 to 9 and 11 (`STUDY_GENTLE=1` in front of it keeps a busy PC usable). After new events: update the project's data (`../scripts/run_all.py`), run `run_study.py`, then `ledger.py score` for the last lock and `ledger.py lock` for the next event.

One point is one percentage point of win rate per match. All comparisons are between lists of the same deck at the same event. "Same person" numbers compare each person only with themselves at other events (`person_pieces` in `common.py`); "all pilots" numbers take out pilot strength (from the pilot's other events) and number of events, which catches about 70% of the difference between pilots. Ranges are standard errors, never smaller than what leaving out one event at a time gives. Players choose their own lists, so something else that changed together with a list can still mislead.

## Older events (`history/`)

These use the 61 events from September 2024 to April 2026 as well (`../data/history`), 83 in all: 138,424 entries, 137,966 of them with a list, and 550,721 matches. Results go to `out_results/` (results only) and `out_all/` (with lists).

| file | question | short answer |
|---|---|---|
| `lessons.py` | Do list-building rules survive a rotation? | Yes. Rules learned since April 2026 grade the lists of 2024–25 about as well as their own season's |
| `people.py` | Does knowing your deck help, and how fast does a record mean something? | About one point a match; 30 matches are two thirds skill |
| `growth.py` | How do people improve? | Mostly in their first six big events |
| `switch.py` | When should you change decks? | For a forecast lead of about two points |
| `decks.py` | How long does a good deck stay good? | Until its cards leave: 96% of a lead with the same cards, 43% after a rotation |
| `rotation.py` | What happened at the last two rotations, and what does that say about the next? | Decks that lose a named Pokémon or 15+ cards disappear, decks that lose few cards grow |
| `outplay.py` | Can you outplay a bad matchup? | Yes. Skill and matchup nearly add up |

Helpers: `build.py` turns raw downloads into the tables in `../data/history` (only needed again if those should change; `../scripts/labs_scrape.py ../data/history/labs 0001 0002 …` fetches them in several hours), `cards.py` gives a card the same identity in old and new lists, `roles.py` sorts older Trainers by their text, `results.py` puts all 83 events into one table, and `fake.py` makes up results with a known effect to check `people.py` and `switch.py`.

To rebuild them from the saved tables, run `run_study.py` first, then these (about ten minutes, in Git Bash or any Unix shell). `../scripts/fetch_card_text.py` is needed once:

```bash
STUDY_ERA=results python tables.py
for f in people growth decks switch rotation outplay; do STUDY_ERA=results python history/$f.py; done
STUDY_ERA=all python tables.py
STUDY_ERA=all python history/lessons.py
python build_page.py
```
