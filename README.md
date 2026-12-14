# Braverse deck simulator

Plays the decks in `my_decks/` against each other under the official Comprehensive Rules
(rev. 1.8). See `sim/RULES_NOTES.md` for the rules implemented and the assumptions still to confirm.

## Run

```
python run_sim.py RED GREEN -n 1000          # win rates (deck names match my_decks/*name*.txt)
python run_sim.py RED GREEN -n 1 --log       # one game, play by play
python run_sim.py RED GREEN --agent random   # random players (engine stress test)
python run_sim.py --all -n 1000 --csv rr.csv  # round robin of every deck, optional CSV
python -m pytest sim/tests -q                # rule and card tests
```

## Layout

| File | What it does |
|---|---|
| `sim/cards.py` | Loads `card_lists/`, maps alt-art ids (`BS8-103@2`) to base ids, parses attack/play costs and damage, validates decks. |
| `sim/engine.py` | Zones, setup and mulligans, turn phases, paying costs, damage and FLIP, fainting, battle with Trap/Blocker step, replacements, Refresh, defeat checks. |
| `sim/effects/` | Hand-written card effects, one file per color (`red.py`, `green.py`, `yellow.py`, `purple.py`, `blue.py`, `black.py`). Every card must be registered (vanilla ones too) or the engine refuses the deck. |
| `sim/agents.py` | `HeuristicAgent` (first-pass AI) and `RandomAgent` (for stress tests). |
| `run_sim.py` | Plays matches and reports win rate, game length and how games ended. |

## Status

| Deck | Cards implemented |
|---|---|
| All 6 decks in `my_decks/` | all 122 distinct cards |

## Adding a card

Find the card's base id, then add a `register("ID", ...)` call in the deck's effects file using
the helpers in `sim/effects/base.py` (`ping`, `buff_attack`, `optional_pay`, `discard`,
`support_to_trash`, `Ability`, `Item`, `Trap`, `Flip`, ...). Add a test in `sim/tests/` for anything
with a condition or an unusual cost.
