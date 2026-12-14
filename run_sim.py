"""Run games between two decks.

    python run_sim.py my_decks/deck_red_blossom.txt my_decks/deck_green_blossom.txt -n 200
    python run_sim.py RED GREEN -n 1 --log          # print one game's play-by-play
    python run_sim.py --all -n 500 --csv results.csv # every pairing (round robin)

Works from any folder: deck names are looked up in this repo's my_decks/.
"""
from __future__ import annotations

import argparse
import collections
import glob
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from sim.agents import HeuristicAgent, LookaheadAgent, RandomAgent  # noqa: E402
from sim.cards import load_deck, validate_deck  # noqa: E402
from sim.engine import Game  # noqa: E402


def resolve_deck(arg: str) -> str:
    if arg.endswith(".txt"):
        p = Path(arg)
        return str(p if p.exists() else REPO / arg)
    hits = glob.glob(str(REPO / "my_decks" / f"*{arg.lower()}*.txt"))
    if len(hits) != 1:
        raise SystemExit(f"Deck {arg!r} matched {hits}")
    return hits[0]


def play_match(path_a, path_b, n=100, seed=0, agent="heuristic", verbose=False):
    da, db = load_deck(path_a), load_deck(path_b)
    for path, d in ((path_a, da), (path_b, db)):
        probs = validate_deck(d)
        if probs:
            raise SystemExit(f"{path}: {probs}")
    make = {"heuristic": lambda s: HeuristicAgent(),
            "lookahead": lambda s: LookaheadAgent(seed=s),
            "deep": lambda s: LookaheadAgent(seed=s, blend=0.5),
            "deep3": lambda s: LookaheadAgent(seed=s, turn_weights=(1 / 3, 1 / 3, 1 / 3)),
            "random": lambda s: RandomAgent(s)}[agent]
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


def short(path) -> str:
    return Path(path).stem.replace("deck_", "")


def _pair_job(args):
    pa, pb, n, seed, agent = args
    return pa, pb, play_match(pa, pb, n, seed, agent)


def round_robin(n, seed, agent, csv_path=None, jobs=None):
    """Every pairing of decks in my_decks/ (A vs B, A != B), n games each, first player alternating."""
    paths = sorted(glob.glob(str(REPO / "my_decks" / "*.txt")))
    names = [short(p) for p in paths]
    rate = {}
    rows = []
    t0 = time.time()
    work = [(pa, pb, n, seed, agent) for i, pa in enumerate(paths) for pb in paths[i + 1:]]
    if jobs > 1:
        from multiprocessing import Pool
        with Pool(jobs) as pool:
            results = pool.map(_pair_job, work)
    else:
        results = [_pair_job(w) for w in work]
    for pa, pb, (wins, reasons, turns) in results:
            decided = wins[0] + wins[1]
            r = wins[0] / decided if decided else 0.5
            rate[(short(pa), short(pb))], rate[(short(pb), short(pa))] = r, 1 - r
            rows.append((short(pa), short(pb), n, wins[0], wins[1], wins[None], sum(turns) / len(turns)))
    width = max(len(x) for x in names)
    print(f"Round robin, {n} games per pairing, {agent} AI ({time.time() - t0:.0f}s). Row deck's win rate vs column deck.\n")
    print(" " * (width + 2) + "".join(f"{x[:10]:>11}" for x in names) + "     overall")
    for a in names:
        cells = [rate.get((a, b)) for b in names]
        overall = sum(c for c in cells if c is not None) / (len(names) - 1)
        print(f"{a:<{width}}  " + "".join(f"{'-':>11}" if c is None else f"{c:>11.0%}" for c in cells) + f"{overall:>12.0%}")
    if csv_path:
        with open(csv_path, "w", newline="") as f:
            w = __import__("csv").writer(f)
            w.writerow(["deck_a", "deck_b", "games", "a_wins", "b_wins", "draws", "avg_turns"])
            w.writerows(rows)
        print(f"\nwrote {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck_a", nargs="?")
    ap.add_argument("deck_b", nargs="?")
    ap.add_argument("--all", action="store_true", help="round robin of every deck in my_decks/")
    ap.add_argument("--csv", help="with --all: write per-pairing results to this CSV file")
    ap.add_argument("-n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--agent", choices=["deep", "deep3", "lookahead", "heuristic", "random"], default="deep",
                    help="AI for both players. deep (default): looks into the next turn, strongest, ~5x slower; "
                         "deep3: three of its own turns ahead, ~2x slower than deep; lookahead: current turn only, fast")
    ap.add_argument("--jobs", type=int, default=os.cpu_count(), help="with --all: parallel worker processes")
    ap.add_argument("--log", action="store_true")
    a = ap.parse_args()
    if a.all:
        return round_robin(a.n, a.seed, a.agent, a.csv, a.jobs)
    if not (a.deck_a and a.deck_b):
        ap.error("give two decks, or --all")
    pa, pb = resolve_deck(a.deck_a), resolve_deck(a.deck_b)
    t0 = time.time()
    wins, reasons, turns = play_match(pa, pb, a.n, a.seed, a.agent, a.log)
    print(f"{Path(pa).name} vs {Path(pb).name}: {a.n} games in {time.time() - t0:.1f}s")
    print(f"  A wins {wins[0]} ({wins[0] / a.n:.0%})  B wins {wins[1]} ({wins[1] / a.n:.0%})  draws {wins[None]}")
    print(f"  avg turns {sum(turns) / len(turns):.1f}")
    for r, c in reasons.most_common():
        print(f"  {c:4d}  {r}")


if __name__ == "__main__":
    main()
