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

Two search settings of `LookaheadAgent`, chosen with `--agent`:

| Agent | Looks ahead | Speed (games/s per core) | Use |
|---|---|---|---|
| `deep` (default) | to the end of the current turn **and** through the opponent's turn and its own next turn; the two scores are averaged | ~5 | accurate deck evaluation |
| `deep3` | like `deep`, but averages scores over three of its own turns | ~2.5 | experiments; helps slow decks, hurts fast ones |
| `lookahead` | to the end of the current turn (opponent's turn for Trap/replacement choices) | ~25 | quick checks, tuning |

How it decides:
- **Own turn:** every main-phase action and support-card choice is tried on a copy of the game, played on with
  the rule-of-thumb policy, and scored.
- **Opponent's turn:** Trap step choices (Trap, reaction, Blocker, nothing) and replacement choices after a
  faint (including leaving the slot empty) are tried the same way.
- **Common random numbers:** every option at a decision is scored on the same sampled deals, so luck
  cancels out of the comparison (worth +4% on its own).
- **Hidden information:** copies redeal what the player can't see (deck order, the opponent's hand).
- **Scoring:** break-area LV (heavier near 10), board, support, hand, payoff Cookies waiting in support for
  support-play decks, and what the opponent could knock out next turn. Weights: `DEFAULT_WEIGHTS` in
  `sim/agents.py`, tunable with `tune_ai.py`.
- Target choices inside effects still use the rule-of-thumb rules.

Measured in mirror matches (same deck both sides):
- Opponent-turn lookahead: 57% vs without. Common random numbers: 54% vs without.
- `deep` vs `lookahead`: 54% overall (Purple 69%, Green 53%). Looking two turns ahead *without* averaging
  in the one-turn score played worse (45%): the simple policy that plays out the extra turns adds too
  much noise on its own.
- For Green Buttercup specifically, `deep` lifts its win rate against the other decks from 30% to 41%.
- `deep3` vs `deep`: 50% overall in mirrors (Purple 64%, Green 55%, but Black 43%, Blue 37%). With only
  Green using it, Green beat the other decks 43% vs 36%, mostly through more patient play against slow
  decks, not more Buttercup loops. It is not the default.

### Buttercup play pattern
`sim/tests/test_engine.py::test_ai_finds_the_buttercup_line` checks the core Buttercup line: with the battle
area full, Buttercup waiting in support and Ancient Healer's Gaze in hand, the AI uses Gaze on the damaged
Cookie (saving its break levels and opening the slot), then Shining Glitter plays Buttercup from support.
The AI does not force the loop: playing a Cookie out of support costs one energy, so it takes the loop when
that beats a second attack or a sturdier board. In games, all the loop's pieces (enabler in play, payoff in
support, free slot) line up on only a few percent of turns with the current list, so support plays are rare;
that is a deck-construction question.

## Tools for longer runs (use every CPU core)

All tools run games in parallel on every core by default (`--jobs N` to limit). Throughput scales close
to linearly with cores: about 5 `deep` or 25 `lookahead` games per second per core.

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
