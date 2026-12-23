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
| 9 | `ledger.py` | locks predictions before an event (`lock NAME`) and scores them afterwards (`score NAME`) |
| 10 | `build_page.py` | puts the numbers into the page in `site/` |
| check | `method_check.py` | plants known effects in the real matches and shows that comparing people with themselves returns them |
| lab | `match_lab.json`, `lab.html` | summary of the simulated games; the simulator itself is kept outside this repository |

`python run_study.py` runs steps 1 to 8 and 10. After new events: update the project's data (`../scripts/run_all.py`), run `run_study.py`, then `ledger.py score` for the last lock and `ledger.py lock` for the next event.

One point is one percentage point of win rate per match. All comparisons are between lists of the same deck at the same event. "Same person" numbers compare each person only with themselves at other events (`person_pieces` in `common.py`); "all pilots" numbers take out pilot strength (from the pilot's other events) and number of events, which catches about 70% of the difference between pilots. Ranges are standard errors, never smaller than what leaving out one event at a time gives. Players choose their own lists, so something else that changed together with a list can still mislead.
