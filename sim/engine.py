"""Game engine: zones, turn structure, costs, damage, battle and rule processing.

Rule numbers refer to the Comprehensive Rules rev. 1.8 (see RULES_NOTES.md).
Card-specific behaviour lives in sim/effects/; the engine calls the hooks there.
"""
from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, field
from typing import Any, Callable

from .cards import Card

MAX_TURNS = 200
MAX_ACTIONS_PER_TURN = 60
_uid = itertools.count(1)


class GameOver(Exception):
    def __init__(self, winner: int | None, reason: str):
        super().__init__(reason)
        self.winner, self.reason = winner, reason


class UnimplementedCard(Exception):
    pass


# --------------------------------------------------------------------------- objects
@dataclass(eq=False)
class CookieInPlay:
    card: Card
    owner: int
    hp: list = field(default_factory=list)        # face-down HP cards, index -1 is the top
    rested: bool = False
    equips: list = field(default_factory=list)
    played_turn: int = 0
    played_from: str = "hand"
    uid: int = field(default_factory=lambda: next(_uid))
    used: dict = field(default_factory=dict)       # ability key -> turn used (Once Per Turn)
    level_override: int | None = None              # "the LV. of this Cookie becomes X" (this turn)

    @property
    def remaining_hp(self) -> int:
        return len(self.hp)

    @property
    def level(self) -> int:
        return self.card.level if self.level_override is None else self.level_override

    def __repr__(self):
        return f"{self.card.name}[{self.remaining_hp}hp{' R' if self.rested else ''}]"


@dataclass(eq=False)
class SupportCard:
    card: Card
    rested: bool = False

    @property
    def color(self) -> str:
        return self.card.color


@dataclass(eq=False)
class StageInPlay:
    card: Card
    owner: int
    rested: bool = False
    uid: int = field(default_factory=lambda: next(_uid))
    used: dict = field(default_factory=dict)

    def __repr__(self):
        return f"{self.card.name}{' R' if self.rested else ''}"


@dataclass
class Mod:
    """A temporary modifier. kind: atk_out (attack damage this Cookie deals),
    dmg_in (attack damage this Cookie receives), cost_reduce (attack cost, value=color),
    no_zero_hp (HP cannot reach 0)."""
    target_uid: int
    kind: str
    value: Any
    until_turn: int | None = None     # expires at end of this turn number
    battle_only: bool = False


@dataclass
class Player:
    idx: int
    agent: Any
    deck: list = field(default_factory=list)
    hand: list = field(default_factory=list)
    trash: list = field(default_factory=list)
    break_area: list = field(default_factory=list)
    battle: list = field(default_factory=list)
    support: list = field(default_factory=list)
    stage: StageInPlay | None = None
    extra: list = field(default_factory=list)
    limbo: list = field(default_factory=list)      # cards being viewed/resolved, not yet placed
    name: str = ""
    random_order: bool = False                     # planning copies: deck order unknown, draw uniformly
    memo: dict = field(default_factory=dict)       # per-player facts that never change (shared with clones)

    @property
    def break_level(self) -> int:
        return sum(c.level for c in self.break_area)

    def active_support(self):
        return [s for s in self.support if not s.rested]

    def cookies_in_hand(self):
        return [c for c in self.hand if c.is_cookie and not c.is_extra and not _special_play(c)]


def _special_play(card: Card) -> bool:
    return card.has_special_play


@dataclass
class Action:
    kind: str                     # play, item, stage, activate, attack, end
    card: Card | None = None
    source: Any = None            # CookieInPlay / StageInPlay for activate, attacker for attack
    target: Any = None
    ability: Any = None

    def __repr__(self):
        bits = [self.kind]
        if self.card: bits.append(self.card.name)
        if self.source is not None: bits.append(repr(self.source))
        if self.ability is not None: bits.append(self.ability.name)
        if self.target is not None: bits.append("-> " + repr(self.target))
        return " ".join(bits)


# --------------------------------------------------------------------------- game
class Game:
    def __init__(self, deck_a: list[Card], deck_b: list[Card], agent_a, agent_b,
                 seed: int | None = None, first: int | None = None, verbose: bool = False,
                 registry: dict | None = None):
        from .effects import REGISTRY
        self.reg = registry if registry is not None else REGISTRY
        for deck in (deck_a, deck_b):
            missing = sorted({c.id + " " + c.name for c in deck if c.id not in self.reg})
            if missing:
                raise UnimplementedCard("Cards without an effect implementation: " + ", ".join(missing))
        self.rng = random.Random(seed)
        self.players = [Player(0, agent_a, list(deck_a)), Player(1, agent_b, list(deck_b))]
        self.first = self.rng.randrange(2) if first is None else first
        self.turn = 0
        self.turn_player = self.first
        self.mods: list[Mod] = []
        self.flags: dict = {}
        self.battle_fainted: list = []
        self.pending_replace = [0, 0]
        self.verbose = verbose
        self.log: list[str] = []
        self.result: GameOver | None = None
        self.in_setup = True

    # ---------------------------------------------------------------- utilities
    def say(self, msg: str):
        if self.verbose:
            self.log.append(f"T{self.turn} P{self.turn_player}: {msg}")

    def opp(self, p: Player) -> Player:
        return self.players[1 - p.idx]

    def owner(self, ck) -> Player:
        return self.players[ck.owner]

    def effects(self, card: Card):
        return self.reg[card.id]

    def card_cost(self, p: Player, card: Card) -> tuple:
        """Play/activation cost of an Item, Trap or Stage (cards can override, e.g. reductions)."""
        eff = self.reg[card.id]
        return tuple(eff.cost_fn(self, p)) if eff.cost_fn else card.play_cost

    def choose(self, p: Player, purpose: str, options: list, optional: bool = True, **ctx):
        """Ask p's agent to pick one option (None allowed if optional)."""
        options = list(options)
        if not options:
            return None
        pick = p.agent.choose(self, p, purpose, options, optional, ctx)
        if pick is None and not optional:
            pick = options[0]
        return pick

    def confirm(self, p: Player, purpose: str, **ctx) -> bool:
        return bool(p.agent.confirm(self, p, purpose, ctx))

    def turn_flag(self, p: Player, key: str):
        return self.flags.get((self.turn, p.idx, key))

    def set_turn_flag(self, p: Player, key: str, value=True):
        self.flags[(self.turn, p.idx, key)] = value

    # ---------------------------------------------------------------- deck / refresh
    def take_top(self, p: Player) -> Card:
        if not p.deck:
            self.refresh(p)
        if not p.deck:      # Refresh left nothing to draw (trash held only the Cookie sent to break)
            raise GameOver(1 - p.idx, f"P{p.idx} could not Refresh (no cards left to make a deck)")
        if p.random_order:  # equivalent to shuffling first, at O(1) per draw
            d = p.deck
            i = self.rng.randrange(len(d))
            d[i], d[-1] = d[-1], d[i]
        return p.deck.pop()

    def refresh(self, p: Player):
        """9-3 / 1-3-9-1: LV.1+ Cookie from trash to break area, trash becomes deck."""
        cookies = [c for c in p.trash if c.is_cookie and c.level >= 1]
        if not cookies:
            raise GameOver(1 - p.idx, f"P{p.idx} could not Refresh (no Cookie in trash)")
        pick = self.choose(p, "refresh_to_break", cookies, optional=False)
        p.trash.remove(pick)
        p.break_area.append(pick)
        for c in [c for c in p.trash if c.is_extra]:
            p.trash.remove(c)
            p.extra.append(c)
        p.deck = p.trash
        p.trash = []
        self.rng.shuffle(p.deck)
        self.say(f"P{p.idx} refreshes; {pick.name} to break area (LV {p.break_level})")
        self.check_defeat()

    def draw(self, p: Player, n: int = 1) -> int:
        for _ in range(n):
            p.hand.append(self.take_top(p))
        return n

    # ---------------------------------------------------------------- costs
    def _cost_after(self, cost: tuple, reductions: list[str]) -> list[str]:
        cost = list(cost)
        for color in reductions:
            if color in cost:
                cost.remove(color)
        return cost

    def payment_plan(self, p: Player, cost, reductions=()) -> list | None:
        """Pick active support cards that pay the cost, or None if impossible (1-3-8-2)."""
        need = self._cost_after(tuple(cost), list(reductions))
        avail = p.active_support()
        chosen: list[SupportCard] = []
        for color in sorted(need, key=lambda c: c == "MIX"):     # colored symbols first
            pool = [s for s in avail if s not in chosen]
            if color == "MIX":
                # keep scarce colors for colored costs: spend PURE, then the most plentiful color
                counts: dict[str, int] = {}
                for s in pool:
                    counts[s.color] = counts.get(s.color, 0) + 1
                pool.sort(key=lambda s: (s.color != "PURE", -counts[s.color]))
                match = pool[:1]
            else:
                match = [s for s in pool if s.color == color][:1]
            if not match:
                return None
            chosen.append(match[0])
        return chosen

    def can_pay(self, p: Player, cost, reductions=()) -> bool:
        """Same answer as payment_plan(...) is not None, without building the plan."""
        if not cost:
            return True
        need = self._cost_after(tuple(cost), list(reductions)) if reductions else cost
        avail: dict = {}
        total = 0
        for s in p.support:
            if not s.rested:
                avail[s.card.color] = avail.get(s.card.color, 0) + 1
                total += 1
        if len(need) > total:
            return False
        for color in need:
            if color != "MIX":
                if avail.get(color, 0) <= 0:
                    return False
                avail[color] -= 1
        return True

    def pay(self, p: Player, cost, reductions=()) -> bool:
        plan = self.payment_plan(p, cost, reductions)
        if plan is None:
            return False
        for s in plan:
            s.rested = True
        return True

    # ---------------------------------------------------------------- zones
    def play_cookie(self, p: Player, card: Card, from_zone: str = "hand",
                    support_card: SupportCard | None = None, triggers: bool = True) -> CookieInPlay | None:
        """Play a Cookie into the battle area (4-7-1); HP from top of deck (3-10-1)."""
        if len(p.battle) >= 2:
            return None
        if from_zone == "hand":
            p.hand.remove(card)
        elif from_zone == "support":
            p.support.remove(support_card)
        elif from_zone == "trash":
            p.trash.remove(card)
        elif from_zone == "break":
            p.break_area.remove(card)
        # from_zone "deck": caller already took the card off the deck
        ck = CookieInPlay(card=card, owner=p.idx, played_turn=self.turn, played_from=from_zone)
        p.battle.append(ck)
        for _ in range(card.hp):
            ck.hp.append(self.take_top(p))
        self.say(f"P{p.idx} plays {card.name} from {from_zone}")
        if triggers and not self.in_setup:
            eff = self.effects(card)
            blocked = self.turn_flag(self.opp(p), "block_opp_on_play_lv2") and card.level >= 2
            if eff.on_play and not blocked:
                self.say(f"effect: on_play {card.name}")
                eff.on_play(self, p, ck)
            if from_zone == "support":
                self.set_turn_flag(p, "played_from_support")
            if from_zone == "support" and eff.on_play_from_support:
                self.say(f"effect: on_play_from_support {card.name}")
                eff.on_play_from_support(self, p, ck)
            if from_zone == "trash" and eff.on_play_from_trash:
                self.say(f"effect: on_play_from_trash {card.name}")
                eff.on_play_from_trash(self, p, ck)
        return ck

    def leave_battle(self, ck: CookieInPlay, to: str, rested: bool = False):
        """Move a Cookie out of the battle area. HP and Equips go to trash."""
        p = self.owner(ck)
        if ck not in p.battle:
            return
        p.battle.remove(ck)
        p.trash.extend(ck.hp)
        p.trash.extend(ck.equips)
        ck.hp, ck.equips = [], []
        if to == "break":
            p.break_area.append(ck.card)
        elif to == "trash":
            p.trash.append(ck.card)
        elif to == "hand":
            p.hand.append(ck.card)
        elif to == "support":
            p.support.append(SupportCard(ck.card, rested=rested))
        elif to == "deck_bottom":
            p.deck.insert(0, ck.card)
        self.pending_replace[p.idx] += 1
        if to == "trash":
            for sp in self.players:
                if sp.stage:
                    hook = self.effects(sp.stage.card).on_cookie_trashed
                    if hook:
                        self.say(f"effect: on_cookie_trashed {sp.stage.card.name}")
                        hook(self, sp, sp.stage, ck)

    def faint(self, ck: CookieInPlay):
        """10-2-1: Cookie to break area."""
        p = self.owner(ck)
        if ck not in p.battle:
            return
        self.say(f"{ck.card.name} (P{p.idx}) faints")
        self.battle_fainted.append(ck)
        eff = self.effects(ck.card)
        self.leave_battle(ck, "break")
        if eff.on_faint:
            self.say(f"effect: on_faint {ck.card.name}")
            eff.on_faint(self, p, ck)
        self.check_defeat()

    def hp_to_trash(self, ck: CookieInPlay, n: int = 1):
        """'Place N cards from the top of that Cookie's HP into the trash' (not damage, no FLIP)."""
        p = self.owner(ck)
        for _ in range(n):
            if ck not in p.battle or not ck.hp:
                break
            p.trash.append(ck.hp.pop())
            if not ck.hp:
                self.faint(ck)

    def mill(self, p: Player, n: int):
        """Top N cards of deck to trash."""
        for _ in range(n):
            p.trash.append(self.take_top(p))

    def view_top(self, p: Player, n: int) -> list:
        """Take the top N cards off the deck into limbo; the caller places them, then calls end_view."""
        for _ in range(n):
            p.limbo.append(self.take_top(p))
        return list(p.limbo)

    def end_view(self, p: Player):
        p.limbo = []

    def top_to_support(self, p: Player, rested: bool):
        p.support.append(SupportCard(self.take_top(p), rested=rested))

    def gain_hp(self, ck: CookieInPlay, n: int = 1):
        p = self.owner(ck)
        for _ in range(n):
            ck.hp.append(self.take_top(p))

    # ---------------------------------------------------------------- damage
    def deal_damage(self, target: CookieInPlay, amount: int, source=None, kind: str = "effect",
                    source_player: Player | None = None) -> int:
        """4-6-2: one HP card at a time, optional FLIP, then faint at 0."""
        owner = self.owner(target)
        if target not in owner.battle:
            return 0
        if kind == "effect" and isinstance(source, CookieInPlay):
            src_p = self.owner(source)
            for holder in src_p.battle:
                bonus = self.effects(holder.card).effect_dmg_bonus
                if bonus and bonus(self, src_p, source, holder):
                    self.say(f"effect: effect_dmg_bonus {holder.card.name}")
                    amount += bonus(self, src_p, source, holder)
        cap = self.effects(target.card).damage_cap
        if cap is not None and amount > cap:
            self.say(f"effect: damage_cap {target.card.name}")
            amount = cap
        amount = max(0, amount)
        dealt = 0
        protected = any(m.target_uid == target.uid and m.kind == "no_zero_hp" for m in self.mods)
        for _ in range(amount):
            if target not in owner.battle or not target.hp:
                break
            if protected and len(target.hp) == 1:
                break
            card = target.hp.pop()
            dealt += 1
            try:
                if card.type == "FLIP":
                    fl = self.effects(card).flip
                    if fl and fl.can(self, owner, target) and self.confirm(owner, "flip", card=card, host=target):
                        self.say(f"FLIP {card.name} on {target.card.name}")
                        fl.run(self, owner, target)
            finally:
                owner.trash.append(card)      # 4-6-2-2: flipped card ends in trash
            if not target.hp:
                self.faint(target)
                break
        if dealt and kind == "effect" and isinstance(source, CookieInPlay):
            sp = self.owner(source)
            if source.card.has_kw("arena"):
                self.set_turn_flag(sp, "arena_effect_damage")
        if dealt:
            self.say(f"{target.card.name} takes {dealt} {kind} damage ({target.remaining_hp} left)")
        return dealt

    # ---------------------------------------------------------------- modifiers
    def add_mod(self, ck, kind: str, value, this_turn=True, battle_only=False, until_turn=None):
        if until_turn is None and this_turn:
            until_turn = self.turn
        self.mods.append(Mod(ck.uid, kind, value, until_turn, battle_only))

    def mod_sum(self, ck, kind: str) -> int:
        return sum(m.value for m in self.mods if m.target_uid == ck.uid and m.kind == kind)

    def attack_cost_reductions(self, ck) -> list[str]:
        return [m.value for m in self.mods if m.target_uid == ck.uid and m.kind == "cost_reduce"]

    def attack_damage(self, attacker: CookieInPlay, target: CookieInPlay) -> int:
        dmg = attacker.card.attack_damage + self.mod_sum(attacker, "atk_out")
        cont = self.effects(attacker.card).atk_bonus
        if cont:
            bonus = cont(self, self.owner(attacker), attacker)
            if bonus and self.verbose and self.battle_fainted == [] and getattr(self, "_logging_attack", False):
                self.say(f"effect: atk_bonus {attacker.card.name}")
            dmg += bonus
        dmg += self.mod_sum(target, "dmg_in")
        return max(0, dmg)

    # ---------------------------------------------------------------- rule processing
    def check_defeat(self):
        """9-1-2, 1-2-1-1."""
        lost = []
        for p in self.players:
            if p.break_level >= 10:
                lost.append((p.idx, f"P{p.idx} break area LV {p.break_level}"))
        if not lost and not self.in_setup:
            for p in self.players:
                if not p.battle and not p.cookies_in_hand() and self.pending_replace[p.idx] == 0:
                    lost.append((p.idx, f"P{p.idx} has no Cookies in battle area or hand"))
        if len(lost) == 2:
            raise GameOver(None, "both players defeated: " + "; ".join(r for _, r in lost))
        if lost:
            raise GameOver(1 - lost[0][0], lost[0][1])

    def process_replacements(self):
        """9-6: turn player, then non-turn player, may play a Cookie per departed Cookie."""
        order = [self.players[self.turn_player], self.players[1 - self.turn_player]]
        for p in order:
            n, self.pending_replace[p.idx] = self.pending_replace[p.idx], 0
            for _ in range(n):
                if len(p.battle) >= 2 or not p.cookies_in_hand():
                    break
                pick = self.choose(p, "replacement", p.cookies_in_hand(), optional=True)
                if pick is None:
                    break
                self.play_cookie(p, pick, "hand")
        self.check_defeat()

    # ---------------------------------------------------------------- setup
    def setup(self):
        """5-2-1."""
        for p in self.players:
            self.rng.shuffle(p.deck)
        mulligans = [0, 0]
        for i in (self.first, 1 - self.first):
            p = self.players[i]
            p.hand = [p.deck.pop() for _ in range(6)]
            if p.agent.mulligan(self, p):
                mulligans[i] += 1
                self._mulligan(p)
            while not p.cookies_in_hand():      # forced re-mulligan, 5-2-1-5
                mulligans[i] += 1
                self._mulligan(p)
        for i in (0, 1):
            if mulligans[i] >= 2:
                o = self.players[1 - i]
                if o.agent.confirm(self, o, "mulligan_bonus_draw", {}):
                    self.draw(o, 1)
        for i in (self.first, 1 - self.first):
            p = self.players[i]
            pick = self.choose(p, "starting_cookie", p.cookies_in_hand(), optional=False)
            self.play_cookie(p, pick, "hand", triggers=False)
        self.in_setup = False

    def _mulligan(self, p: Player):
        p.deck.extend(p.hand)
        p.hand = []
        self.rng.shuffle(p.deck)
        p.hand = [p.deck.pop() for _ in range(6)]

    # ---------------------------------------------------------------- legal actions
    def legal_actions(self, p: Player) -> list[Action]:
        acts: list[Action] = []
        o = self.opp(p)
        if len(p.battle) < 2:
            seen = set()
            for c in p.cookies_in_hand():
                if c.id not in seen:
                    seen.add(c.id)
                    acts.append(Action("play", card=c))
        seen = set()
        for c in p.hand:
            if c.id in seen:
                continue
            seen.add(c.id)
            eff = self.reg[c.id]
            if c.type == "ITEM" and eff.item and self.can_pay(p, self.card_cost(p, c)) and eff.item.can(self, p):
                acts.append(Action("item", card=c))
            if c.type == "STAGE" and self.can_pay(p, self.card_cost(p, c)):
                acts.append(Action("stage", card=c))
            if c.is_cookie and c.has_special_play and eff.special_play and eff.special_play.can(self, p):
                acts.append(Action("special", card=c))
        sources = list(p.battle) + ([p.stage] if p.stage else [])
        for src in sources:
            for ab in self.effects(src.card).activates:
                if self.ability_ready(p, src, ab):
                    acts.append(Action("activate", source=src, ability=ab))
        if not (self.turn == 1):          # 6-5-4-1: first player's first turn
            for a in p.battle:
                if a.rested or not a.card.attack_cost and a.card.attack_damage == 0:
                    continue
                if not self.can_pay(p, a.card.attack_cost, self.attack_cost_reductions(a)):
                    continue
                for t in o.battle:
                    acts.append(Action("attack", source=a, target=t))
        acts.append(Action("end"))
        return acts

    def ability_ready(self, p: Player, src, ab) -> bool:
        if ab.once_per_turn and src.used.get(ab.name) == self.turn:
            return False
        if ab.rest_self and src.rested:
            return False
        if not self.can_pay(p, ab.cost):
            return False
        return ab.can(self, p, src)

    # ---------------------------------------------------------------- actions
    def do_action(self, p: Player, a: Action):
        self.say(f"action: {a}")
        if a.kind == "play":
            self.play_cookie(p, a.card, "hand")
        elif a.kind == "item":
            eff = self.effects(a.card)
            p.hand.remove(a.card)
            self.pay(p, self.card_cost(p, a.card))
            p.trash.append(a.card)                 # 8-3-2: to trash, then resolve
            self.set_turn_flag(p, "item_used")
            eff.item.run(self, p)
        elif a.kind == "special":
            # 4-10: pay the Special Play requirement, then the Cookie is played
            self.effects(a.card).special_play.pay(self, p)
            self.set_turn_flag(p, "special_played")
            self.play_cookie(p, a.card, "hand")
        elif a.kind == "stage":
            p.hand.remove(a.card)
            self.pay(p, self.card_cost(p, a.card))
            if p.stage:
                p.trash.append(p.stage.card)       # 3-6-4-1
            p.stage = StageInPlay(a.card, p.idx)
        elif a.kind == "activate":
            src, ab = a.source, a.ability
            self.pay(p, ab.cost)
            if ab.rest_self:
                src.rested = True
            if ab.once_per_turn:
                src.used[ab.name] = self.turn
            ab.run(self, p, src)
        elif a.kind == "attack":
            self.battle(p, a.source, a.target)
        self.process_replacements()

    def battle(self, p: Player, attacker: CookieInPlay, target: CookieInPlay):
        """7-1."""
        o = self.opp(p)
        attacker.rested = True
        self.pay(p, attacker.card.attack_cost, self.attack_cost_reductions(attacker))
        self.battle_fainted = []
        # 7-1-2 trap step
        options = []
        for c in {c.id: c for c in o.hand if c.type == "TRAP"}.values():
            tr = self.effects(c).trap
            if tr and self.can_pay(o, self.card_cost(o, c)) and tr.can(self, o, attacker, target):
                options.append(("trap", c))
        for ck in o.battle:
            rx = self.effects(ck.card).reaction
            if rx and not (rx.once_per_turn and ck.used.get("reaction") == self.turn) \
                    and self.can_pay(o, rx.cost) and rx.can(self, o, ck, attacker, target):
                options.append(("reaction", ck))
        for ck in o.battle:
            bl = self.effects(ck.card).blocker
            if ck is not target and bl and bl.can(self, o, ck):
                options.append(("blocker", ck))
        pick = self.choose(o, "trap_step", options, optional=True, attacker=attacker, target=target) if options else None
        self.finish_battle(p, attacker, target, pick)

    def finish_battle(self, p: Player, attacker: CookieInPlay, target: CookieInPlay, pick):
        """Rest of 7-1 after the Trap step choice (split out so the AI can try each option on a copy)."""
        o = self.opp(p)
        if pick and pick[0] == "trap":
            c = pick[1]
            o.hand.remove(c)
            self.pay(o, self.card_cost(o, c))
            o.trash.append(c)
            self.say(f"P{o.idx} uses Trap {c.name}")
            self.effects(c).trap.run(self, o, attacker, target)
        elif pick and pick[0] == "reaction":
            ck = pick[1]
            rx = self.effects(ck.card).reaction
            self.pay(o, rx.cost)
            ck.used["reaction"] = self.turn
            self.say(f"P{o.idx} reacts with {ck.card.name}")
            rx.run(self, o, ck, attacker, target)
        elif pick and pick[0] == "blocker":
            ck = pick[1]
            self.effects(ck.card).blocker.pay(self, o, ck)
            self.say(f"P{o.idx} blocks with {ck.card.name}")
            target = ck
        # 7-1-3 damage step
        if attacker in p.battle and target in o.battle:
            self._logging_attack = True
            dmg = self.attack_damage(attacker, target)
            self._logging_attack = False
            self.say(f"{attacker.card.name} attacks {target.card.name} for {dmg}")
            self.deal_damage(target, dmg, source=attacker, kind="attack")
            then = self.effects(attacker.card).attack_then
            if then and attacker in p.battle:
                self.say(f"effect: attack_then {attacker.card.name}")
                then(self, p, attacker, target)
        # 7-1-4 end battle
        self.mods = [m for m in self.mods if not m.battle_only]
        self.battle_fainted = []

    # ---------------------------------------------------------------- turn
    def play_turn(self):
        p = self.players[self.turn_player]
        self.start_turn(p)
        self.support_phase(p)
        self.main_phase(p)
        self.end_turn(p)

    def start_turn(self, p: Player):
        # 6-2 active
        for ck in p.battle:
            ck.rested = False
        if p.stage:
            p.stage.rested = False
        for s in p.support:
            s.rested = False
        # 6-3 draw
        if self.turn != 1:
            self.draw(p, 2)

    def support_phase(self, p: Player):
        # 6-4 support
        if p.hand:
            pick = self.choose(p, "support", p.hand, optional=True)
            self.place_support(p, pick)

    def place_support(self, p: Player, pick):
        if pick is not None:
            p.hand.remove(pick)
            p.support.append(SupportCard(pick))
            self.say(f"P{p.idx} puts {pick.name} in support ({len(p.support)} total)")

    def main_phase(self, p: Player):
        # 6-5 main
        for _ in range(MAX_ACTIONS_PER_TURN):
            acts = self.legal_actions(p)
            a = p.agent.choose_action(self, p, acts)
            if a is None or a.kind == "end":
                break
            self.do_action(p, a)

    def end_turn(self, p: Player):
        # 6-6 end
        for ck in list(p.battle):
            eff = self.effects(ck.card)
            if eff.on_turn_end:
                self.say(f"effect: on_turn_end {ck.card.name}")
                eff.on_turn_end(self, p, ck)
        self.mods = [m for m in self.mods if m.until_turn is None or m.until_turn > self.turn]
        for pl in self.players:
            for ck in pl.battle:
                ck.level_override = None
        self.check_defeat()

    # ---------------------------------------------------------------- cloning (for lookahead AI)
    def clone(self, viewer: int | None = None, seed: int | None = None, rng: random.Random | None = None) -> "Game":
        """Copy of the game state for planning. Card objects are shared (immutable); everything that
        changes is copied. With viewer set, hidden information is re-randomised from that player's
        point of view: both decks are shuffled and the opponent's hand is redrawn from their
        hand + deck, so a plan can't rely on cards the player couldn't know."""
        c = Game.__new__(Game)
        c.reg, c.rng = self.reg, (rng if rng is not None else random.Random(seed))
        c.first, c.turn, c.turn_player = self.first, self.turn, self.turn_player
        c.mods = [Mod(m.target_uid, m.kind, m.value, m.until_turn, m.battle_only) for m in self.mods]
        c.flags = dict(self.flags)
        c.battle_fainted = []
        c.pending_replace = list(self.pending_replace)
        c.verbose, c.log, c.result, c.in_setup = False, [], None, self.in_setup
        c.players = []
        for p in self.players:
            q = Player(p.idx, p.agent, list(p.deck), list(p.hand), list(p.trash), list(p.break_area),
                       [], [SupportCard(s.card, s.rested) for s in p.support], None, list(p.extra),
                       list(p.limbo), p.name, False, p.memo)
            for ck in p.battle:
                q.battle.append(CookieInPlay(ck.card, ck.owner, list(ck.hp), ck.rested, list(ck.equips),
                                             ck.played_turn, ck.played_from, ck.uid, dict(ck.used),
                                             ck.level_override))
            if p.stage:
                q.stage = StageInPlay(p.stage.card, p.stage.owner, p.stage.rested, p.stage.uid,
                                      dict(p.stage.used))
            c.players.append(q)
        if viewer is not None:
            me, opp = c.players[viewer], c.players[1 - viewer]
            me.random_order = opp.random_order = True      # unknown deck order: draw uniformly
            k = len(opp.hand)
            if k:                                           # redeal the opponent's hidden hand
                pool = opp.hand + opp.deck
                idx = set(c.rng.sample(range(len(pool)), k))
                opp.hand = [x for i, x in enumerate(pool) if i in idx]
                opp.deck = [x for i, x in enumerate(pool) if i not in idx]
        return c

    def find(self, obj):
        """The object in this (cloned) game matching obj from the original, by uid."""
        if obj is None:
            return None
        for p in self.players:
            for ck in p.battle:
                if ck.uid == obj.uid:
                    return ck
            if p.stage and p.stage.uid == obj.uid:
                return p.stage
        return None

    def run(self) -> GameOver:
        try:
            self.setup()
            self.check_defeat()
            while self.turn < MAX_TURNS:
                self.turn += 1
                self.play_turn()
                self.turn_player = 1 - self.turn_player
            raise GameOver(None, f"turn limit {MAX_TURNS} reached")
        except GameOver as g:
            self.result = g
            self.say(f"GAME OVER: winner={g.winner} ({g.reason})")
            return g
