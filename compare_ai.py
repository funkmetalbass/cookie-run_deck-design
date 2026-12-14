"""Check whether tuned AI weights actually play better than the defaults.

    python compare_ai.py                       # sim/ai_weights.json vs built-in defaults, all cores
    python compare_ai.py --games 600 --a my_weights.json --b sim/ai_weights.json

Plays weights A against weights B with each deck in my_decks/ on both sides (mirror matches, so deck
strength cancels out), alternating seats and first player, on seeds the tuner never used. Reports A's
win rate per deck and overall with a 95% interval. Above 50% means A plays better.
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

from sim.agents import DEFAULT_WEIGHTS, WEIGHTS_FILE, LookaheadAgent, load_weights  # noqa: E402
from sim.cards import load_deck  # noqa: E402
from sim.engine import Game  # noqa: E402


def _game(args):
    wa, wb, path, seed = args
    d = load_deck(path)
    seat = seed % 2
    agents = [None, None]
    agents[seat] = LookaheadAgent(seed=seed, weights=wa)
    agents[1 - seat] = LookaheadAgent(seed=seed + 1, weights=wb)
    r = Game(d, d, agents[0], agents[1], seed=seed, first=(seed // 2) % 2).run()
    return path, (0.5 if r.winner is None else float(r.winner == seat))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", help="weights JSON for side A (default: sim/ai_weights.json)")
    ap.add_argument("--b", help="weights JSON for side B (default: built-in defaults)")
    ap.add_argument("--games", type=int, default=400, help="games per deck")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--seed", type=int, default=777_000_000, help="seed base (keep away from tuning seeds)")
    a = ap.parse_args()
    wa = load_weights(a.a) if a.a else load_weights(WEIGHTS_FILE)
    wb = load_weights(a.b) if a.b else dict(DEFAULT_WEIGHTS)
    if wa == wb:
        print("A and B weights are identical (no sim/ai_weights.json yet?)")
    paths = sorted(glob.glob(str(REPO / "my_decks" / "*.txt")))
    tasks = [(wa, wb, p, a.seed + i * 100_000 + k) for i, p in enumerate(paths) for k in range(a.games)]
    with Pool(a.jobs) as pool:
        res = pool.map(_game, tasks, chunksize=8)
    total = []
    for p in paths:
        r = [x for q, x in res if q == p]
        total += r
        m = sum(r) / len(r)
        print(f"{Path(p).stem.replace('deck_', ''):26s} A wins {m:5.1%}  (n={len(r)})")
    m = sum(total) / len(total)
    ci = 1.96 * math.sqrt(m * (1 - m) / len(total))
    print(f"{'overall':26s} A wins {m:5.1%} +/- {ci:.1%}  (n={len(total)})")


if __name__ == "__main__":
    main()
