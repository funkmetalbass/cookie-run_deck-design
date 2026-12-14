# Braverse deck simulator

Plays the decks in `my_decks/` against each other under the official Comprehensive Rules
(rev. 1.8). See `sim/RULES_NOTES.md` for the rules implemented and the assumptions still to confirm.

## Run

```
python run_sim.py RED GREEN -n 1000          # win rates (deck names match my_decks/*name*.txt)
python run_sim.py RED GREEN -n 1 --log       # one game, play by play
python run_sim.py RED GREEN --agent heuristic  # faster rule-of-thumb AI instead of the default lookahead
python run_sim.py RED GREEN --agent random   # random players (engine stress test)
python run_sim.py --all -n 1000 --csv rr.csv  # round robin of every deck, optional CSV (all CPU cores)
python compare_decks.py green new_green.txt   # compare deck versions head to head vs the pool
python tune_ai.py                             # self-play tuning of the AI's evaluation weights
python compare_ai.py                          # check tuned weights vs defaults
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

`LookaheadAgent` (the default) plans one turn ahead:
- **Own turn:** at every main-phase choice, and when picking a support card, it tries each legal option on
  a copy of the game, finishes the turn with the rule-of-thumb policy, and scores the position.
- **Opponent's turn:** in the Trap step (Trap, reaction, Blocker, or nothing) and when choosing a
  replacement Cookie after a faint (or leaving the slot empty), it tries each option on a copy, lets the
  opponent finish their turn, and scores the result from its own side.
- **Scoring** counts break-area LV (heavier near 10), board strength, support and hand, Cookies waiting in
  support for support-play decks, and what the opponent could knock out next turn. Weights live in
  `sim/agents.py` (`DEFAULT_WEIGHTS`) and can be tuned with `tune_ai.py`.
- **Hidden information:** each copy reshuffles what the player can't see (both decks, the opponent's hand),
  and every option is averaged over 2 copies.
- Target choices inside effects still use the rule-of-thumb rules.

Measured in mirror matches: the opponent-turn lookahead beats the version without it 57% of the time
(±2%), with the biggest gains for Purple (62%) and Green (59%). Self-play tuning of the scoring weights
(25 generations, ~25,000 games) found nothing significantly better than the defaults, so the weights are
not the bottleneck; longer `tune_ai.py` runs on a many-core machine may still find small gains.

## Tools for longer runs (use every CPU core)

All tools run games in parallel on every core by default (`--jobs N` to limit). Throughput scales close
to linearly with cores: about 27 lookahead games per second per core.

| Tool | What it does | Typical big-machine run |
|---|---|---|
| `run_sim.py --all` | Round robin of every deck in `my_decks/`. | `python run_sim.py --all -n 2000 --csv rr.csv` |
| `compare_decks.py` | Plays deck versions against the rest of the pool on identical deals and reports each version's win rate with a 95% interval and per-opponent rates. Use it to test card swaps. | `python compare_decks.py green a.txt b.txt --games 1000` |
| `tune_ai.py` | Tunes the lookahead AI's evaluation weights by self-play (evolution strategy with a confirmation match before any change is accepted). Writes `sim/ai_weights.json`, which the AI loads automatically. Stop any time; `--resume` continues. | `python tune_ai.py --generations 200 --games 400 --confirm 2000` |
| `compare_ai.py` | Mirror matches of tuned weights vs the defaults on fresh seeds, per deck, with a 95% interval. | `python compare_ai.py --games 2000` |

Notes:
- After tuning, rerun the round robin: deck win rates depend on how well the AI plays each deck.
- `tune_checkpoint.json` and `sim/ai_weights.json` are created by the tuner. Delete `sim/ai_weights.json`
  to go back to the built-in weights.
