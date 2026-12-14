"""Card database loading and parsing of the structured parts of card text.

Only stats and costs are parsed automatically. Effect text is implemented by hand
in sim/effects/, because free-text effects are too varied to parse reliably.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CARD_DIR = REPO / "card_lists"

COLOR_CODES = {"R": "RED", "Y": "YELLOW", "G": "GREEN", "B": "BLUE",
               "P": "PURPLE", "K": "BLACK", "N": "MIX"}
COOKIE_TYPES = {"COOKIE", "FLIP"}

_COST_BLOCK = re.compile(r"^\s*(?:<|《)((?:\{[A-Z]\})+)(?:>|》)")
_SYMBOL = re.compile(r"\{([A-Z])\}")


def parse_cost(symbols: str) -> tuple[str, ...]:
    """'{R}{R}{N}' -> ('RED', 'RED', 'MIX')."""
    return tuple(COLOR_CODES[s] for s in _SYMBOL.findall(symbols))


def base_id(card_id: str) -> str:
    """Alternate-art ids (BS8-103@2) map back to their base card number."""
    return card_id.split("@", 1)[0]


@dataclass(frozen=True)
class Card:
    id: str                 # base id, e.g. BS8-103
    name: str
    type: str               # COOKIE, FLIP, ITEM, TRAP, STAGE, EXTRA
    color: str
    level: int
    hp: int
    keywords: frozenset
    attack_cost: tuple = ()
    attack_damage: int = 0
    play_cost: tuple = ()   # items, traps, stages
    is_extra: bool = False
    raw: dict = field(default_factory=dict, compare=False, hash=False, repr=False)

    @property
    def is_cookie(self) -> bool:
        return self.type in COOKIE_TYPES

    def has_kw(self, kw: str) -> bool:
        return kw.lower() in self.keywords

    # precomputed in _from_raw (card text searches were a hot spot)
    has_special_play: bool = False
    has_skill: bool = False                  # printed with a named skill ({sk} ...) = has 【Skill】


def _int(v) -> int:
    try:
        return int(str(v).replace("＋", "").replace("+", "").strip())
    except (TypeError, ValueError):
        return 0


def _parse_attack(text: str | None) -> tuple[tuple, int]:
    """Attack line: cost block, optional name/{da}, then damage X before any 'Then'."""
    if not text:
        return (), 0
    first = text.replace("\r", "").split("\n")[0]
    m = _COST_BLOCK.match(first)
    if not m:
        return (), 0
    cost = parse_cost(m.group(1))
    rest = first[m.end():]
    rest = rest.split("Then,")[0]
    d = re.search(r"Deals (\d+) damage", rest) or re.search(r"\{da\}\s*(\d+)", rest) \
        or re.search(r"(\d+)\s*$", rest.strip())
    return cost, int(d.group(1)) if d else 0


def _from_raw(c: dict) -> Card:
    ctype = (c.get("type") or "").upper()
    kws = frozenset(k.strip().lower() for k in (c.get("keyword") or "").split(",") if k.strip())
    attack_cost, attack_damage, play_cost = (), 0, ()
    if ctype in COOKIE_TYPES or ctype == "EXTRA":
        attack_cost, attack_damage = _parse_attack(c.get("attackText"))
    else:
        # Item/Trap/Stage text sits in attackText for most sets, description for BS11+
        m = None
        for text in ((c.get("attackText") or "").strip(), (c.get("description") or "").strip()):
            m = _COST_BLOCK.match(text.replace("\r", ""))
            if m:
                break
        play_cost = parse_cost(m.group(1)) if m else ()
    return Card(
        id=base_id(c["id"]), name=c["name"], type=ctype, color=(c.get("color") or "").upper(),
        level=_int(c.get("cardLevel")), hp=_int(c.get("hp")), keywords=kws,
        attack_cost=attack_cost, attack_damage=attack_damage, play_cost=play_cost,
        is_extra=str(c.get("isExtra")) == "1", raw=c,
        has_special_play="【Special Play】" in (c.get("description") or ""),
        has_skill=bool((c.get("skillName") or "").strip()),
    )


@lru_cache(maxsize=1)
def card_db() -> dict[str, Card]:
    """Base id -> Card. Alternate-art entries fill in when the base id is missing."""
    db: dict[str, Card] = {}
    for f in sorted(CARD_DIR.glob("master_*_cardlist.json")):
        for raw in json.loads(f.read_text(encoding="utf-8")):
            bid = base_id(raw["id"])
            if bid not in db or "@" not in raw["id"]:
                db[bid] = _from_raw(raw)
    return db


def get_card(card_id: str) -> Card:
    db = card_db()
    bid = base_id(card_id)
    if bid not in db:
        raise KeyError(f"Unknown card id {card_id!r}")
    return db[bid]


_DECK_LINE = re.compile(r"^\s*(\d+)\s+(.*?)\s+\(([^)]+)\)")


def load_deck(path: str | Path) -> list[Card]:
    """Read a my_decks/*.txt file into a list of 60 Card objects (tags like [BUY] ignored)."""
    cards: list[Card] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = _DECK_LINE.match(line)
        if m:
            cards += [get_card(m.group(3))] * int(m.group(1))
    return cards


def validate_deck(cards: list[Card]) -> list[str]:
    """Deck construction problems per rule 5-1-1 (empty list = legal)."""
    problems = []
    if len(cards) != 60:
        problems.append(f"deck has {len(cards)} cards, needs exactly 60 (5-1-1)")
    flips = sum(c.type == "FLIP" for c in cards)
    if flips > 16:
        problems.append(f"{flips} FLIP cards, max 16 (5-1-1-3)")
    counts: dict[str, int] = {}
    for c in cards:
        counts[c.id] = counts.get(c.id, 0) + 1
    problems += [f"{k}: {n} copies, max 4 (5-1-1-4)" for k, n in counts.items() if n > 4]
    extras = [c.id for c in cards if c.is_extra]
    if extras:
        problems.append(f"EXTRA cards in main deck: {sorted(set(extras))}")
    return problems
