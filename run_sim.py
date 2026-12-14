"""Run games between two decks.

    python -m sim.run my_decks/deck_red_blossom.txt my_decks/deck_green_blossom.txt -n 200
    python -m sim.run RED GREEN -n 1 --log          # print one game's play-by-play
"""
from __future__ import annotations

import argparse
import collections
import glob
import time

from .agents import HeuristicAgent, RandomAgent
from .cards import load_deck, validate_deck
from .engine import Game


def resolve_deck(arg: str) -> str:
    if arg.endswith(".txt"):
        return arg
    hits = glob.glob(f"my_decks/*{arg.lower()}*.txt")
    if len(hits) != 1:
        raise SystemExit(f"Deck {arg!r} matched {hits}")
    return hits[0]


def play_match(path_a, path_b, n=100, seed=0, agent="heuristic", verbose=False):
    da, db = load_deck(path_a), load_deck(path_b)
    for path, d in ((path_a, da), (path_b, db)):
        probs = validate_deck(d)
        if probs:
            raise SystemExit(f"{path}: {probs}")
    make = (lambda s: HeuristicAgent()) if agent == "heuristic" else (lambda s: RandomAgent(s))
    wins = collections.Counter()
    reasons = collections.Counter()
    turns = []
    for i in range(n):
        g = Game(da, db, make(seed * 1000 + 2 * i), make(seed * 1000 + 2 * i + 1),
                 seed=seed * 100000 + i, first=i % 2, verbose=verbose)
        r = g.run()
        wins[r.winner] += 1
        reasons[r.reason.split(" ", 1)[1] if r.reason.startswith("P") else r.reason] += 1
        turns.append(g.turn)
        if verbose:
            print("\n".join(g.log))
    return wins, reasons, turns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck_a")
    ap.add_argument("deck_b")
    ap.add_argument("-n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--agent", choices=["heuristic", "random"], default="heuristic")
    ap.add_argument("--log", action="store_true")
    a = ap.parse_args()
    pa, pb = resolve_deck(a.deck_a), resolve_deck(a.deck_b)
    t0 = time.time()
    wins, reasons, turns = play_match(pa, pb, a.n, a.seed, a.agent, a.log)
    print(f"{pa} vs {pb}: {a.n} games in {time.time() - t0:.1f}s")
    print(f"  A wins {wins[0]} ({wins[0] / a.n:.0%})  B wins {wins[1]} ({wins[1] / a.n:.0%})  draws {wins[None]}")
    print(f"  avg turns {sum(turns) / len(turns):.1f}")
    for r, c in reasons.most_common():
        print(f"  {c:4d}  {r}")


if __name__ == "__main__":
    main()
