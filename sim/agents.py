"""Players. RandomAgent stress-tests the engine; HeuristicAgent is the first-pass AI (plan step 4
will replace it with something smarter)."""
from __future__ import annotations

import random

from .engine import Action, CookieInPlay, SupportCard


# Cards that play Cookies from the support area (Lilybell, Shining Glitter, Melon Soda, Meat Dumpling King,
# Green Tea Mousse, the Arena stages, Kumiho, Cream Ferret, Herb Teapot, Truffle, Pudding a la Mode)
SUPPORT_ENABLERS = {"BS4-058", "BS7-055", "P-167", "BS8-051", "BS7-046", "BS7-065", "BS12-048",
                    "BS7-045", "BS12-051", "BS12-044", "P-115", "BS7-057"}


class RandomAgent:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def mulligan(self, g, p):
        return self.rng.random() < 0.2

    def choose(self, g, p, purpose, options, optional, ctx):
        if optional and self.rng.random() < 0.2:
            return None
        return self.rng.choice(options)

    def confirm(self, g, p, purpose, ctx):
        return self.rng.random() < 0.7

    def choose_action(self, g, p, actions):
        if self.rng.random() < 0.15:
            return actions[-1]          # end
        return self.rng.choice(actions)


class HeuristicAgent:
    """Simple rules of thumb: develop the board, use damage, attack where it gains the most."""

    name = "heuristic-v1"

    # ------------------------------------------------------------ helpers
    @staticmethod
    def main_color(p):
        cached = p.memo.get("main_color")
        if cached is None:
            counts = {}
            for c in p.hand + p.deck + [s.card for s in p.support]:
                counts[c.color] = counts.get(c.color, 0) + 1
            cached = max(counts, key=counts.get) if counts else None
            p.memo["main_color"] = cached
        return cached

    def keep_value(self, g, p, card) -> float:
        """How much we want a card in hand (low = fine to put in support or discard)."""
        if card.is_cookie:
            v = card.level * 1.5 + card.hp * 0.5
            if len(p.battle) >= 2:
                v -= 2
            if card.type == "FLIP":
                v -= 1
        elif card.type == "TRAP":
            v = 3.5
        elif card.type == "ITEM":
            v = 3
        elif card.type == "STAGE":
            v = 0.5 if p.stage else 2.5
        else:
            v = 1
        return v

    @staticmethod
    def has_support_engine(g, p) -> bool:
        """True if p runs cards that play Cookies from the support area (cached per player)."""
        cached = p.memo.get("support_engine")
        if cached is None:
            cards = p.hand + p.deck + p.trash + [s.card for s in p.support] + [c.card for c in p.battle]
            cached = sum(c.id in SUPPORT_ENABLERS for c in cards) >= 3
            p.memo["support_engine"] = cached
        return cached

    def hold_slot_for_support(self, g, p) -> bool:
        """Leave a battle-area slot empty on the opponent's turn so that next turn a stashed payoff
        Cookie (Buttercup etc.) can be played from support by an enabler already in reach."""
        if g.turn_player == p.idx or not p.battle or not self.has_support_engine(g, p):
            return False
        if not any(s.card.is_cookie and g.effects(s.card).on_play_from_support for s in p.support):
            return False
        enabler_in_play = any(c.card.id in ("BS4-058", "BS7-055") for c in p.battle) or \
            (p.stage is not None and p.stage.card.id in ("BS7-065", "BS12-048"))
        enabler_in_hand = any(c.id in ("P-167",) for c in p.hand) and len(p.battle) == 0
        return enabler_in_play or enabler_in_hand

    def slot_would_unlock_engine(self, g, p, mover=None) -> bool:
        """Battle area full, an enabler ready to use, a payoff waiting in support, and a non-enabler
        LV.2-or-lower Cookie that could step back into support."""
        if len(p.battle) < 2 or not self.has_support_engine(g, p):
            return False
        ready = [c for c in p.battle if c.card.id in ("BS7-055", "BS4-058") and c.used.get(
            "Pink Supercar" if c.card.id == "BS7-055" else "Blossoming Lyre") != g.turn]
        payoff = any(s.card.is_cookie and g.effects(s.card).on_play_from_support for s in p.support)
        movable = [c for c in p.battle if c.level <= 2 and c.card.id not in ("BS7-055", "BS4-058")]
        if mover is not None:
            movable = [mover] if mover in p.battle and mover.card.id not in ("BS7-055", "BS4-058") else []
        return bool(ready) and payoff and bool(movable)

    @staticmethod
    def threat(ck: CookieInPlay) -> float:
        return ck.card.attack_damage + ck.level

    # ------------------------------------------------------------ interface
    def mulligan(self, g, p):
        return False

    def choose(self, g, p, purpose, options, optional, ctx):
        o = g.opp(p)
        if purpose == "replacement" and g.turn_player == p.idx:
            return None      # own turn: playing from hand in the main phase is the same, so keep options open
        if purpose == "replacement" and self.hold_slot_for_support(g, p):
            return None
        if purpose == "play_from_support" and self.has_support_engine(g, p):
            hurt = any(c.remaining_hp <= 2 and c.level <= 2 for c in p.battle)
            def prio(s):
                c = s.card
                if c.name == "Buttercup Cookie":
                    return 3 if hurt or len(p.battle) >= 1 else 1
                if g.effects(c).on_play_from_support:
                    return 2
                return 0
            return max(options, key=lambda s: (prio(s), s.card.level, s.card.hp))
        if purpose in ("starting_cookie", "replacement", "play_from_support", "play_from_zone"):
            key = (lambda s: (s.card.level, s.card.hp)) if isinstance(options[0], SupportCard) \
                else (lambda c: (c.hp, -c.level)) if purpose == "starting_cookie" else (lambda c: (c.level, c.hp))
            return max(options, key=key)
        if purpose == "support":
            if self.has_support_engine(g, p):
                payoff = [c for c in options if c.is_cookie and g.effects(c).on_play_from_support]
                others = [c for c in p.cookies_in_hand() if not g.effects(c).on_play_from_support]
                if payoff and (p.battle or others):
                    return max(payoff, key=lambda c: c.level)
            main = self.main_color(p)
            cookies_in_hand = p.cookies_in_hand()
            if not p.battle and len(cookies_in_hand) <= 1:
                cands = [c for c in options if not c.is_cookie] or None
                if cands is None:
                    return None
                options = cands
            return min(options, key=lambda c: (c.color != main, self.keep_value(g, p, c)))
        if purpose == "refresh_to_break":
            return min(options, key=lambda c: c.level)
        if purpose == "damage":
            amount = ctx.get("amount", 1)
            kills = [c for c in options if c.remaining_hp <= amount]
            if kills:
                return max(kills, key=lambda c: c.level)
            return max(options, key=lambda c: (c.level, -c.remaining_hp))
        if purpose in ("buff_attack", "cost_reduce"):
            ready = [c for c in options if not c.rested] or options
            return max(ready, key=self.threat)
        if purpose == "debuff_attack":
            att = ctx.get("attacker")
            return att if att in options else max(options, key=self.threat)
        if purpose == "protect":
            t = ctx.get("target")
            return t if t in options else max(options, key=lambda c: c.level)
        if purpose == "discard":
            return min(options, key=lambda c: self.keep_value(g, p, c))
        if purpose in ("support_to_trash", "support_to_hand"):
            main = self.main_color(p)
            return min(options, key=lambda s: (not s.rested, s.color == main))
        if purpose == "own_to_support" and self.has_support_engine(g, p):
            non_enabler = [c for c in options if c.card.id not in ("BS7-055", "BS4-058")]
            options = non_enabler or options
            hurt = [c for c in options if c.remaining_hp <= 2]
            if hurt:
                return max(hurt, key=lambda c: (c.level, -c.remaining_hp))
            reusable = [c for c in options if g.effects(c.card).on_play_from_support]
            if reusable:
                return min(reusable, key=lambda c: c.remaining_hp)
            return min(options, key=lambda c: (c.level, c.remaining_hp)) if optional else options[0]
        if purpose == "own_to_support":
            weak = [c for c in options if c.remaining_hp <= 1]
            if weak:
                return min(weak, key=lambda c: c.level)
            return None if optional else min(options, key=lambda c: (c.remaining_hp, c.level))
        if purpose == "rest_opp_support":
            return options[0]
        if purpose in ("remove_opp", "rest_opp"):
            cookies = [c for c in options if isinstance(c, CookieInPlay)]
            if not cookies:
                return options[0]                       # a Stage
            return max(cookies, key=lambda c: (c.level, self.threat(c), c.remaining_hp))
        if purpose == "sacrifice_own":
            return min(options, key=lambda c: (c.level, c.remaining_hp, c.card.attack_damage))
        if purpose == "hand_to_break":
            return min(options, key=lambda c: (c.level, self.keep_value(g, p, c)))
        if purpose == "break_to_trash":
            return max(options, key=lambda c: c.level)
        if purpose in ("trash_to_hand", "view_pick"):
            return max(options, key=lambda c: (c.level if c.is_cookie else 0, self.keep_value(g, p, c)))
        if purpose == "hand_to_support":
            payoff = [c for c in options if c.is_cookie and g.effects(c).on_play_from_support]
            cookies = payoff or [c for c in options if c.is_cookie]
            return max(cookies, key=lambda c: c.level) if cookies else None
        if purpose == "trash_to_support":
            return max(options, key=lambda c: c.level)
        if purpose == "hand_to_deck":
            return min(options, key=lambda c: self.keep_value(g, p, c))
        if purpose == "set_active":
            return max(options, key=self.threat)
        if purpose == "trap_step":
            att, tgt = ctx["attacker"], ctx["target"]
            dmg = g.attack_damage(att, tgt)
            if dmg >= tgt.remaining_hp or tgt.level >= 3:
                traps = [x for x in options if x[0] == "trap"]
                # block with a Cookie that survives, or one whose loss costs fewer break-area levels
                blocks = [x for x in options if x[0] == "blocker"
                          and (x[1].remaining_hp > dmg or (dmg >= tgt.remaining_hp and x[1].level < tgt.level))]
                reacts = [x for x in options if x[0] == "reaction"]
                return (blocks or traps or reacts or [None])[0]
            return None
        return options[0]

    def confirm(self, g, p, purpose, ctx):
        cost = str(ctx.get("cost", ""))
        if purpose == "pay_optional" and cost.startswith("discard"):
            return len(p.hand) >= 3
        if purpose == "pay_optional" and cost.startswith("mill"):
            return len(p.deck) > 15
        if purpose in ("put_on_top", "angel_self_trash", "return_to_hand"):
            return False
        if purpose == "self_trash_ramp":
            ck = ctx.get("ck")
            return ck is not None and ck.remaining_hp <= 2
        if purpose == "clover_swap":
            return any(c.is_cookie and (c.level >= 2 or g.effects(c).on_play_from_support) for c in p.hand)
        if purpose == "pompom_lock":
            return len(p.hand) >= 3
        return True

    def choose_action(self, g, p, actions: list[Action]):
        by = {}
        for a in actions:
            by.setdefault(a.kind, []).append(a)
        if "special" in by:
            return max(by["special"], key=lambda a: a.card.level)
        # play from support first when it brings a better Cookie than the hand can (green's engine)
        develop = [a for a in by.get("activate", []) if a.ability.tag == "develop"]
        if develop and "play" in by:
            from .effects.base import support_cookies
            best_support = max((s.card.level for s in support_cookies(p)), default=0)
            best_hand = max(a.card.level for a in by["play"])
            payoff_waiting = any(g.effects(s.card).on_play_from_support for s in support_cookies(p))
            if best_support >= best_hand or payoff_waiting:
                return develop[0]
        if "play" in by:
            return max(by["play"], key=lambda a: (a.card.level, a.card.hp))
        if "stage" in by and p.stage is None:
            return by["stage"][0]
        for a in by.get("activate", []):
            ab = a.ability
            if ab.sacrifice and len(p.support) < 5:
                continue
            if ab.tag == "buff" and not (isinstance(a.source, CookieInPlay) and not a.source.rested
                                         and g.opp(p).battle and g.can_pay(p, a.source.card.attack_cost)):
                continue
            if ab.tag in ("damage", "develop", "buff", "ramp", "removal"):
                return a
            if ab.tag == "draw_risky":
                low = [c for c in p.hand if c.is_cookie and c.level == 1]
                if low and p.break_level + 1 <= 5 and len(p.hand) <= 5:
                    return a
            if ab.tag == "enable_sp":
                lv1_black = [c for c in p.battle if c.level == 1 and c.card.color == "BLACK"]
                if not lv1_black and any(c.has_special_play and c.level == 2 for c in p.hand):
                    return a
            if ab.tag == "untap" and a.source.rested and g.can_pay(p, a.source.card.attack_cost + ab.cost) \
                    and g.opp(p).battle:
                return a
            if ab.tag == "mill" and len(p.trash) < 15 and len(p.deck) > 20:
                return a
        for a in by.get("activate", []):
            if a.ability.tag == "slot" and self.slot_would_unlock_engine(g, p, mover=a.source):
                return a
        can_attack = "attack" in by
        for a in by.get("item", []):
            if g.effects(a.card).item.tag == "rescue" and any(c.remaining_hp <= 1 and c.level <= 2 for c in p.battle):
                return a
            if g.effects(a.card).item.tag == "rescue" and self.slot_would_unlock_engine(g, p):
                return a
            tag = g.effects(a.card).item.tag
            if tag in ("damage", "defense", "removal", "disrupt", "draw", "develop") or (tag == "buff" and can_attack):
                return a
        if can_attack:
            return max(by["attack"], key=lambda a: self._attack_score(g, a))
        for a in by.get("item", []):
            if g.effects(a.card).item.tag == "utility" and len(p.trash) < 15:
                return a
        for a in by.get("activate", []):
            if a.ability.tag in ("utility", "cycle") and len(p.hand) < 4:
                if a.ability.name == "Cherry Cola" and not p.cookies_in_hand():
                    continue
                return a
        return by["end"][0]

    def _attack_score(self, g, a):
        dmg = g.attack_damage(a.source, a.target)
        kill = dmg >= a.target.remaining_hp
        return (kill * a.target.level * 10) + min(dmg, a.target.remaining_hp) + a.target.level * 0.5


# =============================================================================== lookahead
WIN = 1000.0

# Evaluation weights. Defaults are the hand-set values; tune_ai.py searches better ones through self-play
# and writes sim/ai_weights.json, which LookaheadAgent loads automatically when present.
DEFAULT_WEIGHTS = {
    "break": 6.0,          # per break-area LV difference (opponent minus mine)
    "break_over5": 0.8,    # extra per LV above 5 (danger grows toward 10)
    "break_over7": 1.5,    # extra per LV above 7
    "ck_level": 1.2,       # per LV of each Cookie in battle
    "ck_hp": 0.7,          # per remaining HP card
    "ck_atk": 0.8,         # per point of printed attack damage
    "empty_board": -4.0,   # no Cookie in battle
    "support": 0.9,        # per support card up to 7
    "support_over7": 0.3,  # per support card beyond 7
    "stash": 1.5,          # per payoff Cookie waiting in support (support-play decks, max 2)
    "hand": 0.35,          # per card in hand up to 8
    "hand_cookie": 1.5,    # at least one playable Cookie in hand
    "no_hand_cookie": -3.0,
    "threat_in": 4.0,      # break LV the opponent could take from me next turn
    "threat_out": 0.0,     # break LV I could take from the opponent on my next turn
    "trash15": 0.0,        # having 15+ cards in trash (purple payoffs)
}
WEIGHTS_FILE = __import__("pathlib").Path(__file__).with_name("ai_weights.json")


def load_weights(path=None) -> dict:
    """Default weights, overridden by sim/ai_weights.json (or `path`) if it exists."""
    import json
    w = dict(DEFAULT_WEIGHTS)
    f = __import__("pathlib").Path(path) if path else WEIGHTS_FILE
    if f.exists():
        data = json.loads(f.read_text())
        w.update({k: float(v) for k, v in data.get("weights", data).items() if k in DEFAULT_WEIGHTS})
    return w


def evaluate(g, p, W=DEFAULT_WEIGHTS) -> float:
    """Static score of a position from p's point of view (higher is better for p)."""
    o = g.opp(p)

    def danger(b):
        return W["break"] * (b + max(0, b - 5) * W["break_over5"] + max(0, b - 7) * W["break_over7"])

    def board(pl):
        v = 0.0
        for ck in pl.battle:
            v += W["ck_level"] * ck.level + W["ck_hp"] * ck.remaining_hp + W["ck_atk"] * ck.card.attack_damage
        if not pl.battle:
            v += W["empty_board"]
        return v

    def resources(pl):
        sup = len(pl.support)
        stash = 0.0
        if HeuristicAgent.has_support_engine(g, pl):
            stash = W["stash"] * min(2, sum(1 for s in pl.support if s.card.is_cookie
                                            and g.effects(s.card).on_play_from_support))
        has_cookie = bool(pl.cookies_in_hand())
        return (stash + W["support"] * min(sup, 7) + W["support_over7"] * max(0, sup - 7)
                + W["hand"] * min(len(pl.hand), 8)
                + (W["hand_cookie"] if has_cookie else W["no_hand_cookie"])
                + (W["trash15"] if len(pl.trash) >= 15 else 0.0))

    score = danger(o.break_level) - danger(p.break_level) + board(p) - board(o) + resources(p) - resources(o)
    if W["threat_in"]:
        score -= W["threat_in"] * threat(g, o, p)
    if W["threat_out"]:
        score += W["threat_out"] * threat(g, p, o)
    return score


def threat(g, att_p, def_p) -> float:
    """Break-area LV att_p could inflict on def_p's battle area on att_p's next turn: every Cookie
    untaps, support refreshes, and each attacker KOs the highest-level target it can. Ignores traps
    and effects; it's a quick estimate of what the opponent threatens."""
    energy = len(att_p.support)
    targets = sorted(def_p.battle, key=lambda c: -c.level)
    hp = {c.uid: c.remaining_hp for c in targets}
    dealt = 0.0
    for a in sorted(att_p.battle, key=lambda c: -c.card.attack_damage):
        cost = len(a.card.attack_cost)
        dmg = a.card.attack_damage + g.mod_sum(a, "atk_out") * 0
        cont = g.effects(a.card).atk_bonus
        if cont:
            dmg += cont(g, att_p, a)
        if cost > energy or dmg <= 0:
            continue
        alive = [t for t in targets if hp[t.uid] > 0]
        if not alive:
            break
        kill = [t for t in alive if hp[t.uid] <= dmg]
        t = kill[0] if kill else alive[0]
        energy -= cost
        hp[t.uid] -= dmg
        if hp[t.uid] <= 0:
            dealt += t.level
    return dealt


_weights_cache: dict = {}


def _CACHED_WEIGHTS() -> dict:
    if "w" not in _weights_cache:
        _weights_cache["w"] = load_weights()
    return _weights_cache["w"]


class LookaheadAgent(HeuristicAgent):
    """Search-based player.

    For each decision it copies the game, re-deals the hidden cards it can't know, applies the option,
    plays on with the rule-of-thumb policy and scores the result with `evaluate`, averaging over
    `samples` copies.

    horizon=1: own-turn options are scored at the end of the current turn; opponent-turn options
               (Trap step, replacement) at the end of the opponent's turn.
    horizon=2: play continues one full turn further (own turn -> opponent's turn -> own next turn, or
               opponent's turn -> own next turn) so plans that pay off a turn later, like stashing a
               Cookie in support for a support play, are visible.
    crn=True:  common random numbers. Every option at a decision is scored on the same sampled
               deals, so the comparison between options isn't swamped by luck.
    Target choices inside effects still use the HeuristicAgent rules."""

    name = "lookahead-v2"

    def __init__(self, samples: int = 2, opponent_turn: bool = False, seed: int = 0, weights: dict | None = None,
                 trap_lookahead: bool = True, reply_lookahead: bool = True, horizon=1, crn: bool = True,
                 blend: float = 0.0, turn_weights=None):
        self.horizon_setting = horizon          # 1, 2, or "engine" (2 only for support-play decks)
        self.horizon = 1 if horizon == "engine" else horizon
        self.blend = blend                      # >0: score = (1-blend)*horizon-1 + blend*horizon-2
        # general form: weights for the score at the end of my current turn, my next turn, the one after...
        self.turn_weights = tuple(turn_weights) if turn_weights else (
            (1 - blend, blend) if blend > 0 else None)
        self.crn = crn
        self.weights = weights if weights is not None else _CACHED_WEIGHTS()
        self.trap_lookahead = trap_lookahead
        self.reply_lookahead = reply_lookahead
        self.samples = samples
        self.opponent_turn = opponent_turn
        self.rng = random.Random(seed)
        self.base = HeuristicAgent()

    # ---------------------------------------------------------- rollouts
    def _seeds(self) -> list:
        """One seed per sample, shared by every option of the current decision when crn is on."""
        return [self.rng.randrange(1 << 31) for _ in range(self.samples)]

    def _copy(self, g, p, seed):
        c = g.clone(viewer=p.idx, seed=seed) if seed is not None else g.clone(viewer=p.idx, rng=self.rng)
        for pl in c.players:
            pl.agent = self.base
        return c

    def _multi_turn(self, c, cp, p, first_value, skip_opp) -> float:
        """Weighted average of scores at the end of each of p's turns. first_value is the score now.
        skip_opp: the opponent's turn has just ended, so the next turn to play is p's own."""
        from .engine import GameOver
        vals = [first_value]
        for k in range(1, len(self.turn_weights)):
            try:
                if not (skip_opp and k == 1):
                    self._next_turn(c, 1 - p.idx)
                self._next_turn(c, p.idx)
                vals.append(evaluate(c, cp, self.weights))
            except GameOver as e:
                end = 0.0 if e.winner is None else (WIN if e.winner == p.idx else -WIN)
                vals += [end] * (len(self.turn_weights) - len(vals))
                break
        return sum(w * v for w, v in zip(self.turn_weights, vals))

    def _horizon(self, g, p) -> int:
        if self.horizon_setting == "engine":
            return 2 if self.has_support_engine(g, p) else 1
        return self.horizon

    @staticmethod
    def _next_turn(c, who):
        c.turn += 1
        c.turn_player = who
        c.play_turn()

    def _rollout(self, g, p, apply, seeds=None) -> float:
        """apply(c, cp) performs the option in clone c; returns True if the turn should end now."""
        from .engine import GameOver
        total = 0.0
        for s in (seeds if seeds is not None else [None] * self.samples):
            c = self._copy(g, p, s)
            cp = c.players[p.idx]
            try:
                end_now = apply(c, cp)
                if not end_now:
                    c.main_phase(cp)
                c.end_turn(cp)
                h = self._horizon(g, p)
                if self.turn_weights:
                    total += self._multi_turn(c, cp, p, first_value=evaluate(c, cp, self.weights), skip_opp=False)
                    continue
                if h >= 2:
                    self._next_turn(c, 1 - p.idx)
                    self._next_turn(c, p.idx)
                elif self.opponent_turn:
                    self._next_turn(c, 1 - p.idx)
                total += evaluate(c, cp, self.weights)
            except GameOver as e:
                total += 0.0 if e.winner is None else (WIN if e.winner == p.idx else -WIN)
        return total / self.samples

    @staticmethod
    def _translate(c, a: Action) -> Action:
        return Action(a.kind, card=a.card, source=c.find(a.source), target=c.find(a.target), ability=a.ability)

    # ---------------------------------------------------------- decisions
    def choose_action(self, g, p, actions):
        if len(actions) == 1:
            return actions[0]
        best, best_score = None, None
        seeds = self._seeds() if self.crn else None
        for a in actions:
            if a.kind == "end":
                score = self._rollout(g, p, lambda c, cp: True, seeds)
            else:
                def apply(c, cp, a=a):
                    c.do_action(cp, self._translate(c, a))
                    return False
                score = self._rollout(g, p, apply, seeds)
            if best_score is None or score > best_score:
                best, best_score = a, score
        return best

    def _reply_rollout(self, g, p, apply, seeds=None) -> float:
        """Score a decision p makes during the opponent's turn: apply(c, cp, ap) performs it on a copy,
        then the opponent finishes the turn with the base policy (and with horizon 2, p plays its next
        turn too) and the position is scored for p."""
        from .engine import GameOver
        att_owner = g.turn_player
        total = 0.0
        for s in (seeds if seeds is not None else [None] * self.samples):
            c = self._copy(g, p, s)
            cp, ap = c.players[p.idx], c.players[att_owner]
            try:
                apply(c, cp, ap)
                c.main_phase(ap)
                c.end_turn(ap)
                if self.turn_weights:
                    total += self._multi_turn(c, cp, p, first_value=evaluate(c, cp, self.weights), skip_opp=True)
                    continue
                if self._horizon(g, p) >= 2:
                    self._next_turn(c, p.idx)
                total += evaluate(c, cp, self.weights)
            except GameOver as e:
                total += 0.0 if e.winner is None else (WIN if e.winner == p.idx else -WIN)
        return total / max(1, len(seeds) if seeds is not None else self.samples)

    def _trap_step(self, g, p, options, attacker, target):
        """Try each Trap/reaction/Blocker option, and doing nothing, on copies of the game."""
        best, best_score = None, None
        seeds = self._seeds() if self.crn else None
        for pick in [None] + list(options):
            def apply(c, cp, ap, pick=pick):
                pk = pick if pick is None or pick[0] == "trap" else (pick[0], c.find(pick[1]))
                c.finish_battle(ap, c.find(attacker), c.find(target), pk)
                c.process_replacements()
            score = self._reply_rollout(g, p, apply, seeds)
            if best_score is None or score > best_score + 1e-9:
                best, best_score = pick, score
        return best

    def _replacement(self, g, p, options):
        """On the opponent's turn: which Cookie (if any) to play into a slot freed by a faint."""
        best, best_score = None, None
        seeds = self._seeds() if self.crn else None
        for card in [None] + list({c.id: c for c in options}.values()):
            def apply(c, cp, ap, card=card):
                c.pending_replace[cp.idx] = 0
                if card is not None and card in cp.hand and len(cp.battle) < 2:
                    c.play_cookie(cp, card, "hand")
                c.process_replacements()
            score = self._reply_rollout(g, p, apply, seeds)
            if best_score is None or score > best_score + 1e-9:
                best, best_score = card, score
        return best

    def choose(self, g, p, purpose, options, optional, ctx):
        if purpose == "trap_step" and self.trap_lookahead:
            return self._trap_step(g, p, options, ctx["attacker"], ctx["target"])
        if purpose == "replacement" and self.reply_lookahead and g.turn_player != p.idx:
            return self._replacement(g, p, options)
        if purpose == "support" and g.turn_player == p.idx:
            cands = list({c.id: c for c in options}.values()) + [None]
            best, best_score = None, None
            seeds = self._seeds() if self.crn else None
            for card in cands:
                def apply(c, cp, card=card):
                    c.place_support(cp, card if card is None or card in cp.hand else None)
                    return False
                score = self._rollout(g, p, apply, seeds)
                if best_score is None or score > best_score:
                    best, best_score = card, score
            return best
        return super().choose(g, p, purpose, options, optional, ctx)
