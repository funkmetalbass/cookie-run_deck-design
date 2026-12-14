"""Compare versions of a deck head to head against the rest of the pool.

    python compare_decks.py green my_variants/green_a.txt my_variants/green_b.txt
    python compare_decks.py red candidate.txt --games 1000

The first argument names the deck in my_decks/ being replaced (e.g. "green" matches
my_decks/deck_green_buttercup.txt); the current list is always included as the baseline. Every
version plays `games` games against each of the other decks in my_decks/, alternating seats and
first player, using the SAME seeds for every version so they face the same deals. That pairing
makes small differences visible with far fewer games than independent runs.

Whole-list comparison like this proved more reliable than per-card statistics: card values
depend heavily on the rest of the list.
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import sys
from multiprocessing import Pool
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from sim.agents import HeuristicAgent, LookaheadAgent  # noqa: E402
from sim.cards import load_deck, validate_deck  # noqa: E402
from sim.engine import Game  # noqa: E402

AGENTS = {"deep": lambda s: LookaheadAgent(seed=s, blend=0.5),
          "deep3": lambda s: LookaheadAgent(seed=s, turn_weights=(1 / 3, 1 / 3, 1 / 3)),
          "lookahead": lambda s: LookaheadAgent(seed=s), "heuristic": lambda s: HeuristicAgent()}


def _game(args):
    version, path, opp, seed, agent = args
    d, o = load_deck(path), load_deck(opp)
    seat = seed % 2
    decks = (d, o) if seat == 0 else (o, d)
    make = AGENTS[agent]
    r = Game(decks[0], decks[1], make(seed), make(seed + 1), seed=seed, first=(seed // 2) % 2).run()
    return version, Path(opp).stem, (0.5 if r.winner is None else float(r.winner == seat))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck", help="which deck in my_decks/ these are versions of (substring of the file name)")
    ap.add_argument("versions", nargs="*", help="deck list files to compare with the current list")
    ap.add_argument("--games", type=int, default=400, help="games per version per opponent")
    ap.add_argument("--agent", choices=list(AGENTS), default="deep")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--seed", type=int, default=5_000_000)
    a = ap.parse_args()

    hits = glob.glob(str(REPO / "my_decks" / f"*{a.deck.lower()}*.txt"))
    if len(hits) != 1:
        raise SystemExit(f"{a.deck!r} matched {hits}")
    base = hits[0]
    versions = {"current": base}
    for v in a.versions:
        versions[Path(v).stem] = str(Path(v).resolve())
    for name, path in versions.items():
        probs = validate_deck(load_deck(path))
        if probs:
            raise SystemExit(f"{name}: {probs}")
    opps = [p for p in sorted(glob.glob(str(REPO / "my_decks" / "*.txt"))) if p != base]
    tasks = [(name, path, opp, a.seed + j * 100_000 + k, a.agent)
             for name, path in versions.items() for j, opp in enumerate(opps) for k in range(a.games)]
    with Pool(a.jobs) as pool:
        res = pool.map(_game, tasks, chunksize=8)

    short = [Path(o).stem.replace("deck_", "")[:12] for o in opps]
    print(f"{'version':24s} {'overall':>14s}  " + "  ".join(f"{s:>12s}" for s in short))
    for name in versions:
        r = [x for v, _, x in res if v == name]
        m = sum(r) / len(r)
        ci = 1.96 * math.sqrt(m * (1 - m) / len(r))
        per = [sum(x for v, o, x in res if v == name and o == Path(op).stem) / a.games for op in opps]
        print(f"{name[:24]:24s} {m:6.1%} +/-{ci:4.1%}  " + "  ".join(f"{p:12.0%}" for p in per))


if __name__ == "__main__":
    main()
