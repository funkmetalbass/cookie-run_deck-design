"""Tune the lookahead AI's evaluation weights by self-play.

    python tune_ai.py                          # defaults: all CPU cores, 30 generations
    python tune_ai.py --generations 200 --games 400 --confirm 2000      # long run on a big machine
    python tune_ai.py --resume                 # continue from the last checkpoint

Method: a natural evolution strategy with antithetic (mirrored) sampling, built for noisy win/loss
fitness.
  1. Each generation draws `pairs` random directions e. For each, weights (mean + sigma*e) and
     (mean - sigma*e) both play `games` games against the current mean, on the SAME seeds, decks and
     seats, so most of the luck cancels in the difference.
  2. The mean moves along the average of (score+ - score-) * e: a gradient estimate that pools every
     game played, instead of trusting the single luckiest candidate.
  3. Every `validate_every` generations the mean plays `confirm` fresh games against the built-in
     defaults. It is saved only if it beats the best saved weights' validation score and beats the
     defaults at z >= 2 (about 97.7% one-sided).

Saved weights go to sim/ai_weights.json; LookaheadAgent loads that file automatically. A checkpoint (tune_checkpoint.json) lets you stop and resume at any time.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from sim.agents import DEFAULT_WEIGHTS, WEIGHTS_FILE, LookaheadAgent, load_weights  # noqa: E402
from sim.cards import load_deck  # noqa: E402
from sim.engine import Game  # noqa: E402

CHECKPOINT = REPO / "tune_checkpoint.json"
# Mutation scale per weight (absolute). Weights at 0 can still move.
SCALE = {k: max(abs(v), 1.0) * 0.25 for k, v in DEFAULT_WEIGHTS.items()}

_DECKS: list = []


def _init(deck_paths):
    global _DECKS
    _DECKS = [load_deck(p) for p in deck_paths]


def _game(args):
    """One game: weights `a` vs weights `b`. Returns 1 if a wins, 0 if b wins, 0.5 for a draw."""
    wa, wb, da, db, seed = args
    seat = seed % 2
    decks = (_DECKS[da], _DECKS[db]) if seat == 0 else (_DECKS[db], _DECKS[da])
    agents = [None, None]
    agents[seat] = LookaheadAgent(seed=seed, weights=wa)
    agents[1 - seat] = LookaheadAgent(seed=seed + 1, weights=wb)
    r = Game(decks[0], decks[1], agents[0], agents[1], seed=seed, first=(seed // 2) % 2).run()
    if r.winner is None:
        return 0.5
    return 1.0 if r.winner == seat else 0.0


def match(pool, wa, wb, n, seed0, n_decks):
    rng = random.Random(seed0)
    pairs = [(i, j) for i in range(n_decks) for j in range(n_decks)]
    tasks = []
    for k in range(n):
        da, db = pairs[rng.randrange(len(pairs))]
        tasks.append((wa, wb, da, db, seed0 + k))
    res = pool.map(_game, tasks, chunksize=max(1, n // (4 * (pool._processes or 1))))
    return sum(res) / len(res)


def zscore(p, n):
    return (p - 0.5) / math.sqrt(0.25 / n)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--generations", type=int, default=40)
    ap.add_argument("--pairs", type=int, default=4, help="mirrored direction pairs per generation")
    ap.add_argument("--games", type=int, default=120, help="games per candidate vs the mean")
    ap.add_argument("--sigma", type=float, default=0.5, help="exploration step (x per-weight scale)")
    ap.add_argument("--lr", type=float, default=3.0, help="learning rate on the gradient estimate")
    ap.add_argument("--validate-every", type=int, default=5)
    ap.add_argument("--confirm", type=int, default=800, help="games vs defaults at each validation")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--start", choices=["file", "default"], default="file",
                    help="start from sim/ai_weights.json if present (file) or the built-in defaults")
    a = ap.parse_args()

    deck_paths = sorted(glob.glob(str(REPO / "my_decks" / "*.txt")))
    keys = list(DEFAULT_WEIGHTS)
    rng = random.Random(a.seed)
    if a.resume and CHECKPOINT.exists():
        ck = json.loads(CHECKPOINT.read_text())
        mean, gen0, history, best_val = ck["mean"], ck["generation"], ck["history"], ck["best_val"]
        rng.seed(a.seed + gen0)
        print(f"resumed at generation {gen0}")
    else:
        mean = load_weights() if a.start == "file" else dict(DEFAULT_WEIGHTS)
        gen0, history, best_val = 0, [], 0.5
    start_weights = dict(mean)
    print(f"{len(deck_paths)} decks, {a.jobs} worker processes, {a.pairs} pairs x {a.games} games "
          f"per generation, validation every {a.validate_every} gens ({a.confirm} games)")
    seed_base = 10_000_000 * a.seed
    n_decks = len(deck_paths)
    with Pool(a.jobs, initializer=_init, initargs=(deck_paths,)) as pool:
        for gen in range(gen0, gen0 + a.generations):
            t0 = time.time()
            grad = {k: 0.0 for k in keys}
            diffs = []
            for i in range(a.pairs):
                e = {k: rng.gauss(0, 1) for k in keys}
                plus = {k: mean[k] + a.sigma * e[k] * SCALE[k] for k in keys}
                minus = {k: mean[k] - a.sigma * e[k] * SCALE[k] for k in keys}
                pair_seed = seed_base + gen * 100_000 + i * 1_000
                fp = match(pool, plus, mean, a.games, pair_seed, n_decks)
                fm = match(pool, minus, mean, a.games, pair_seed, n_decks)
                diffs.append(fp - fm)
                for k in keys:
                    grad[k] += (fp - fm) * e[k] / (2 * a.pairs)
            for k in keys:
                mean[k] += a.lr * a.sigma * grad[k] * SCALE[k]
            line = f"gen {gen + 1:3d}  mean |score+ - score-| {sum(abs(d) for d in diffs) / len(diffs):5.1%}"
            rec = {"gen": gen + 1, "diffs": diffs}
            if (gen + 1) % a.validate_every == 0:
                v = match(pool, mean, dict(DEFAULT_WEIGHTS), a.confirm, seed_base + 9_000_000 + gen * 10_000, n_decks)
                z = zscore(v, a.confirm)
                line += f"  vs defaults {v:5.1%} (z={z:+.1f})"
                rec["val"] = v
                if z >= 2.0 and v > best_val:
                    best_val = v
                    WEIGHTS_FILE.write_text(json.dumps({"weights": mean, "generation": gen + 1,
                                                        "winrate_vs_defaults": v, "games": a.confirm}, indent=2))
                    line += "  -> SAVED"
            history.append(rec)
            print(line + f"  [{time.time() - t0:.0f}s]", flush=True)
            CHECKPOINT.write_text(json.dumps({"mean": mean, "generation": gen + 1, "history": history,
                                              "best_val": best_val}, indent=2))

    print("\nweights (start -> current mean):")
    for k in keys:
        print(f"  {k:15s} {start_weights[k]:7.2f} -> {mean[k]:7.2f}")
    print(f"\nbest saved validation vs defaults: {best_val:.1%}" if best_val > 0.5 else
          "\nno validation beat the defaults significantly yet; nothing saved")
    print("Check the gain with: python compare_ai.py")


if __name__ == "__main__":
    main()
