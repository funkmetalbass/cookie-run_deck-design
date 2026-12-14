# Braverse deck simulator

Plays the decks in `my_decks/` against each other under the official Comprehensive Rules
(rev. 1.8). See `sim/RULES_NOTES.md` for the rules implemented and the assumptions still to confirm.

## Run

```
python run_sim.py RED GREEN -n 1000          # win rates (deck names match my_decks/*name*.txt)
python run_sim.py RED GREEN -n 1 --log       # one game, play by play
python run_sim.py RED GREEN --agent heuristic  # faster rule-of-thumb AI instead of the default lookahead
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
| `sim/agents.py` | `LookaheadAgent` (default), `HeuristicAgent` (rule-of-thumb) and `RandomAgent` (stress tests). |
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

## The AI

`LookaheadAgent` plans one turn ahead. At every main-phase choice, and when picking a support card,
it tries each legal option on a copy of the game, finishes the rest of its turn with the
rule-of-thumb policy, and scores the position. The score counts break-area LV (weighted more
heavily near 10), board strength, support and hand size, and what the opponent's Cookies could
knock out on their next turn with the energy they will have. Each option is averaged over 2 copies,
and in each copy the cards the player can't see (both decks and the opponent's hand) are
reshuffled, so it never plans around hidden information. Target choices, Traps and Blockers still
use the rule-of-thumb rules.

In mirror matches it beats `HeuristicAgent` about 66% of the time (55–75% depending on the deck).
Simulating the opponent's whole next turn was tried and played *worse* (60%): with random draws
that rollout added more noise than information.
