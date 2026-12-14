# Braverse deck simulator

Plays the decks in `my_decks/` against each other under the official Comprehensive Rules
(rev. 1.8). See `RULES_NOTES.md` for the rules implemented and the assumptions still to confirm.

## Run

```
python -m sim.run RED GREEN -n 1000          # win rates (deck names match my_decks/*name*.txt)
python -m sim.run RED GREEN -n 1 --log       # one game, play by play
python -m sim.run RED GREEN --agent random   # random players (engine stress test)
python -m pytest sim/tests -q                # rule and card tests
```

## Layout

| File | What it does |
|---|---|
| `cards.py` | Loads `card_lists/`, maps alt-art ids (`BS8-103@2`) to base ids, parses attack/play costs and damage, validates decks. |
| `engine.py` | Zones, setup and mulligans, turn phases, paying costs, damage and FLIP, fainting, battle with Trap/Blocker step, replacements, Refresh, defeat checks. |
| `effects/` | Hand-written card effects, one file per deck. Every card must be registered (vanilla ones too) or the engine refuses the deck. |
| `agents.py` | `HeuristicAgent` (first-pass AI) and `RandomAgent` (for stress tests). |
| `run.py` | Plays matches and reports win rate, game length and how games ended. |

## Status

| Deck | Cards implemented |
|---|---|
| Red Blossom | all 24 |
| Green Blossom | all 22 |
| Black, Blue, Purple, Yellow | not yet |

## Adding a card

Find the card's base id, then add a `register("ID", ...)` call in the deck's effects file using
the helpers in `effects/base.py` (`ping`, `buff_attack`, `optional_pay`, `discard`,
`support_to_trash`, `Ability`, `Item`, `Trap`, `Flip`, ...). Add a test in `tests/` for anything
with a condition or an unusual cost.
