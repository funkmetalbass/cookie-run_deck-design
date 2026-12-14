#!/usr/bin/env python3
"""
Fetch the CookieRun: Braverse card database from DotGG and write one JSON
file per color (master_red_cardlist.json, master_blue_cardlist.json, ...).

Manual corrections live in card_corrections.json and are applied on top of the
fetched data, so fixes to bad upstream fields survive every refresh.

Usage:
    python make_card_list.py [output_dir]
    python make_card_list.py --apply-only [output_dir]   # re-patch, no download
    python make_card_list.py --corrections other.json [output_dir]

Requires: requests  (pip install requests)
"""

import argparse
import json
import sys
import time
from pathlib import Path

import requests

BASE = "https://api.dotgg.gg"
VERSION_URL = "https://butterfly.dotgg.gg/?game=cookierun"
GAME = "cookierun"

# Cards with no color (the MIX-only ones like GingerBrave) land here.
COLORLESS_FILE = "colorless"

# Manual corrections, looked up next to this script by default.
CORRECTIONS_FILE = Path(__file__).with_name("card_corrections.json")

# Pricing/market noise stripped from every card before writing.
# Note: the API spells the artist field "illusrtrator" -- both spellings are
# listed so this keeps working if they ever fix it.
DROP_KEYS = {
    "illustrator",
    "illusrtrator",
    "img_status",
    "marketIds",
    "price",
    "foilPrice",
    "deltaPrice",
    "deltaFoilPrice",
    "delta7dPrice",
    "delta7dPriceFoil",
    "price_date",
    "hasNormal",
    "hasFoil",
}

UA = {"User-Agent": "braverse-color-split/1.0"}


def data_version() -> str:
    """Current card-data version, used as the cache-busting key."""
    try:
        v = requests.get(VERSION_URL, headers=UA, timeout=15).text.strip()
        return v if v.isdigit() else "0"
    except requests.RequestException:
        return "0"


def fetch_cards() -> list[dict]:
    """Pull every card and rehydrate the indexed rows into dicts."""
    version = data_version()
    time.sleep(1)  # DotGG asks for no more than 1 request/second

    resp = requests.get(
        f"{BASE}/cgfw/getcards",
        params={"game": GAME, "mode": "indexed", "cache": version},
        headers=UA,
        timeout=60,
    )
    resp.raise_for_status()
    payload = resp.json()

    if not isinstance(payload, dict) or "names" not in payload:
        raise SystemExit(f"Unexpected response from getcards: {payload!r:.200}")

    names = payload["names"]
    keep = [(i, n) for i, n in enumerate(names) if n not in DROP_KEYS]
    return [{n: row[i] for i, n in keep} for row in payload["data"]]


def load_corrections(path: Path) -> dict[str, dict]:
    """Read the corrections file. Missing file is fine -- nothing to apply."""
    if not path.exists():
        print(f"No corrections file at {path}; skipping.")
        return {}

    with path.open(encoding="utf-8") as f:
        raw = json.load(f)

    if not isinstance(raw, dict):
        raise SystemExit(f"{path}: expected a JSON object mapping card id -> fields.")

    out: dict[str, dict] = {}
    for card_id, fields in raw.items():
        if card_id.startswith("_"):  # notes, README, etc.
            continue
        if not isinstance(fields, dict):
            raise SystemExit(f"{path}: entry for {card_id!r} must be an object.")
        edits = {k: v for k, v in fields.items() if not k.startswith("_")}
        if "_for_name" in fields:
            edits["_for_name"] = fields["_for_name"]
        if edits:
            out[card_id] = edits
    return out


def matching_edits(card: dict, corrections: dict[str, dict]) -> tuple[dict, list[str]]:
    """
    Edits that apply to this card, plus the correction keys they came from.

    An exact id ('P-103') matches only that printing. A key ending in '@*'
    ('P-103@*') also matches the alternate-art variants -- but only those with
    the same card name, because upstream reuses '@N' ids for unrelated cards.
    The exact key is applied last so it wins on conflict.
    """
    card_id = str(card.get("id") or "")
    base_id = card_id.partition("@")[0]

    edits: dict = {}
    used: list[str] = []

    wildcard = f"{base_id}@*"
    if wildcard in corrections:
        target_name = corrections[wildcard].get("_for_name")
        if target_name is None or str(card.get("name") or "") == target_name:
            edits.update(corrections[wildcard])
            used.append(wildcard)

    if card_id in corrections:
        edits.update(corrections[card_id])
        used.append(card_id)

    return edits, used


def apply_corrections(cards: list[dict], corrections: dict[str, dict]) -> list[dict]:
    """Apply corrections in place and report what changed."""
    if not corrections:
        return cards

    matched: set[str] = set()
    changed = 0

    for card in cards:
        edits, used = matching_edits(card, corrections)
        if not edits:
            continue
        matched.update(used)

        edits = {k: v for k, v in edits.items() if not k.startswith("_")}
        applied = {k: v for k, v in edits.items() if card.get(k) != v}
        if not applied:
            continue

        for field, value in applied.items():
            old = card.get(field)
            card[field] = value
            print(f"  {card.get('id')} ({card.get('name')}): {field} {old!r} -> {value!r}")
        changed += 1

    print(f"Applied corrections to {changed} card(s).")

    stale = sorted(set(corrections) - matched)
    if stale:
        print("WARNING: no card matched these correction keys (typo or removed card?):")
        for key in stale:
            print(f"  {key}")

    return cards


def read_existing(out_dir: Path) -> list[dict]:
    """Load every master_*_cardlist.json back in, for --apply-only runs."""
    files = sorted(out_dir.glob("master_*_cardlist.json"))
    if not files:
        raise SystemExit(f"No master_*_cardlist.json files found in {out_dir}.")

    cards: list[dict] = []
    for path in files:
        with path.open(encoding="utf-8") as f:
            cards.extend(json.load(f))
    print(f"Loaded {len(cards)} cards from {len(files)} existing file(s).")
    return cards


def color_key(card: dict) -> str:
    """Filename stem for a card's color."""
    color = (card.get("color") or "").strip()
    return color.lower().replace(" ", "-") if color else COLORLESS_FILE


def sort_key(card: dict):
    """Sort by set, then numerically by card number, promos after their base."""
    number = str(card.get("number") or "")
    base, _, variant = number.partition("@")
    try:
        base_n = int(base)
    except ValueError:
        base_n = 0
    return (str(card.get("setId") or ""), base_n, variant, str(card.get("id") or ""))


def write_buckets(cards: list[dict], out_dir: Path) -> None:
    buckets: dict[str, list[dict]] = {}
    for card in cards:
        buckets.setdefault(color_key(card), []).append(card)

    for key in sorted(buckets):
        group = sorted(buckets[key], key=sort_key)
        path = out_dir / f"master_{key}_cardlist.json"
        with path.open("w", encoding="utf-8") as f:
            json.dump(group, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print(f"  {path}  ({len(group)} cards)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out_dir", nargs="?", default="card_lists",
                        help="directory to write the per-color files into")
    parser.add_argument("--corrections", type=Path, default=CORRECTIONS_FILE,
                        help="path to the manual corrections JSON")
    parser.add_argument("--apply-only", action="store_true",
                        help="re-apply corrections to the existing files, no download")
    parser.add_argument("--no-corrections", action="store_true",
                        help="write the raw upstream data with no corrections")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.apply_only:
        cards = read_existing(out_dir)
    else:
        cards = fetch_cards()
        print(f"Fetched {len(cards)} cards.")

    if not args.no_corrections:
        apply_corrections(cards, load_corrections(args.corrections))

    write_buckets(cards, out_dir)


if __name__ == "__main__":
    main()
