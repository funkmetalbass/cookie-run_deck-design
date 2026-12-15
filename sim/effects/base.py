"""Building blocks for card effects.

Each implemented card registers a CardEffects object keyed by its base card id.
A card with no rules text still needs an explicit registration (VANILLA), so the
engine can refuse decks that contain cards nobody has checked.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

_true = lambda *a, **k: True


@dataclass
class Ability:
    """An 【Activate】 / {mob} ability on a Cookie or Stage."""
    name: str
    run: Callable                      # run(g, p, src)
    cost: tuple = ()
    can: Callable = _true              # can(g, p, src) -> bool (non-energy conditions/costs)
    once_per_turn: bool = False
    rest_self: bool = False
    tag: str = "utility"               # hint for AI: damage, buff, ramp, develop, utility
    sacrifice: bool = False            # costs a support card (AI treats as expensive)


@dataclass
class Flip:
    run: Callable                      # run(g, owner, host_cookie)
    can: Callable = _true


@dataclass
class Item:
    run: Callable                      # run(g, p)
    can: Callable = _true              # can(g, p)
    tag: str = "utility"


@dataclass
class Trap:
    run: Callable                      # run(g, defender, attacker, target)
    can: Callable = _true              # can(g, defender, attacker, target)


@dataclass
class Blocker:
    cost: tuple = ()
    rest_self: bool = False

    def can(self, g, p, ck) -> bool:
        if self.rest_self and ck.rested:
            return False
        return g.can_pay(p, self.cost)

    def pay(self, g, p, ck):
        g.pay(p, self.cost)
        if self.rest_self:
            ck.rested = True


@dataclass
class Reaction:
    """'When your opponent's Cookie attacks' abilities, used in the Trap step (7-1-2)."""
    run: Callable                      # run(g, p, ck, attacker, target)
    can: Callable = _true              # can(g, p, ck, attacker, target)
    cost: tuple = ()
    once_per_turn: bool = False


@dataclass
class SpecialPlay:
    """【Special Play】 requirement (4-10): can(g, p) and pay(g, p)."""
    can: Callable
    pay: Callable


@dataclass
class CardEffects:
    on_play: Optional[Callable] = None                # (g, p, ck)
    on_play_from_support: Optional[Callable] = None   # (g, p, ck)
    on_faint: Optional[Callable] = None               # (g, p, ck)
    on_turn_end: Optional[Callable] = None            # (g, p, ck)
    on_play_from_trash: Optional[Callable] = None     # (g, p, ck)
    on_cookie_trashed: Optional[Callable] = None      # stages: (g, stage_owner, stage, ck)
    reaction: Optional[Reaction] = None
    special_play: Optional[SpecialPlay] = None
    cost_fn: Optional[Callable] = None                # (g, p) -> cost tuple, overrides printed cost
    activates: list = field(default_factory=list)
    attack_then: Optional[Callable] = None            # (g, p, attacker, target)
    flip: Optional[Flip] = None
    atk_bonus: Optional[Callable] = None              # continuous (g, p, ck) -> int
    effect_dmg_bonus: Optional[Callable] = None       # continuous (g, p, source_ck, holder_ck) -> int
    item: Optional[Item] = None
    trap: Optional[Trap] = None
    blocker: Optional[Blocker] = None
    damage_cap: Optional[int] = None                  # 'any damage of N+1 or more received is reduced to N'
    notes: str = ""


VANILLA = CardEffects(notes="no rules text beyond its attack")

REGISTRY: dict[str, CardEffects] = {}


def register(*ids: str, **kw):
    eff = kw.pop("effects", None) or CardEffects(**kw)
    for i in ids:
        if i in REGISTRY:
            raise ValueError(f"{i} registered twice")
        REGISTRY[i] = eff
    return eff


# ------------------------------------------------------------------ query helpers
def opp_cookies(g, p, pred=None):
    return [c for c in g.opp(p).battle if pred is None or pred(c)]


def own_cookies(g, p, pred=None, exclude=None):
    return [c for c in p.battle if c is not exclude and (pred is None or pred(c))]


def support_cookies(p, pred=None):
    return [s for s in p.support if s.card.is_cookie and not s.card.is_extra
            and (pred is None or pred(s.card))]


# ------------------------------------------------------------------ action helpers
def optional_pay(g, p, cost, purpose="pay_optional", **ctx) -> bool:
    """'Then, <can be used as ...>' / optional '<cost>' effects (8-1-2, 10-2-4)."""
    if not g.can_pay(p, cost):
        return False
    if not g.confirm(p, purpose, cost=cost, **ctx):
        return False
    return g.pay(p, cost)


def ping(g, p, source, amount=1, count=1, pred=None, purpose="damage"):
    """'Select up to N of your opponent's Cookies. That Cookie receives X damage.'"""
    hit = []
    for _ in range(count):
        opts = [c for c in opp_cookies(g, p, pred) if c not in hit]
        t = g.choose(p, purpose, opts, optional=True, amount=amount)
        if t is None:
            break
        hit.append(t)
    for t in hit:
        g.deal_damage(t, amount, source=source, kind="effect", source_player=p)
    return hit


def discard(g, p, n=1) -> bool:
    """Cost 'Discard N cards' (10-2-3). False if not enough cards."""
    if len(p.hand) < n:
        return False
    for _ in range(n):
        c = g.choose(p, "discard", p.hand, optional=False)
        p.hand.remove(c)
        p.trash.append(c)
    return True


def support_to_trash(g, p) -> bool:
    """'Place 1 card from your support area into the trash.'"""
    if not p.support:
        return False
    s = g.choose(p, "support_to_trash", p.support, optional=False)
    p.support.remove(s)
    p.trash.append(s.card)
    return True


def buff_attack(g, p, amount, pred=None, exclude=None, purpose="buff_attack"):
    t = g.choose(p, purpose, own_cookies(g, p, pred, exclude), optional=True, amount=amount)
    if t is not None:
        g.add_mod(t, "atk_out", amount)
    return t


# ------------------------------------------------------------------ common shared effects
FLIP_DISCARD_GAIN_HP = Flip(
    can=lambda g, p, host: len(p.hand) >= 1,
    run=lambda g, p, host: discard(g, p) and g.gain_hp(host, 1),
)
FLIP_DRAW_1 = Flip(run=lambda g, p, host: g.draw(p, 1))


def flip_attack(cost, damage):
    """FLIP text that repeats the card's attack ('<{Y}{Y}> The Essence of Magic'): pay the cost and
    deal the attack's damage to one opposing Cookie (see RULES_NOTES assumption 12)."""
    def run(g, p, host):
        if opp_cookies(g, p) and optional_pay(g, p, cost, why="ping"):
            ping(g, p, None, damage)
    return Flip(can=lambda g, p, host: g.can_pay(p, cost) and bool(opp_cookies(g, p)), run=run)


def discard_matching(g, p, pred, purpose="discard") -> bool:
    """Cost 'Discard 1 <kind of> card'. False if none."""
    opts = [c for c in p.hand if pred(c)]
    if not opts:
        return False
    c = g.choose(p, purpose, opts, optional=False)
    p.hand.remove(c)
    p.trash.append(c)
    return True


def remove_cookie(g, p, ck, to):
    """Move a Cookie out of the battle area by effect. to='break' counts as fainting."""
    if to == "break":
        g.faint(ck)
    else:
        g.leave_battle(ck, to)


def play_from(g, p, zone_cards, zone, purpose="play_from_zone", optional=True):
    """'Play up to 1 <kind of> Cookie from your <zone>.'"""
    if len(p.battle) >= 2 or not zone_cards:
        return None
    c = g.choose(p, purpose, zone_cards, optional=optional)
    if c is None:
        return None
    return g.play_cookie(p, c, zone)


def is_arena(card):
    return card.has_kw("arena")
