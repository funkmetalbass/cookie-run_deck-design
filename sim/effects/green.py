"""Cards in my_decks/deck_green_blossom.txt."""
from .base import (VANILLA, Ability, Item, Trap, FLIP_DISCARD_GAIN_HP, FLIP_DRAW_1, discard,
                   opp_cookies, optional_pay, own_cookies, ping, register, support_cookies,
                   support_to_trash)

G = "GREEN"


def _play_from_support(g, p, pred=None, purpose="play_from_support"):
    if len(p.battle) >= 2:
        return None
    s = g.choose(p, purpose, support_cookies(p, pred), optional=True)
    if s is not None:
        return g.play_cookie(p, s.card, "support", support_card=s)


# Buttercup Cookie (P-104)
def _buttercup_support(g, p, ck):
    t = g.choose(p, "own_to_support", own_cookies(
        g, p, lambda c: c.level <= 2 and c.card.name != "Buttercup Cookie", exclude=ck))
    if t is not None:
        g.leave_battle(t, "support", rested=True)


def _buttercup_then(g, p, attacker, target):
    if target in g.opp(p).battle and p.support and g.confirm(p, "pay_optional", why="ping",
                                                              cost="support card to hand"):
        s = g.choose(p, "support_to_hand", p.support, optional=False)
        p.support.remove(s)
        p.hand.append(s.card)
        g.deal_damage(target, 1, source=attacker, kind="effect", source_player=p)


register("P-104", on_play_from_support=_buttercup_support, attack_then=_buttercup_then)

# Strawberry Crepe (ST3-002) and Blackberry (ST3-005): Activate once/turn, support card -> trash: ping 1
for _id, _name in (("ST3-002", "Strawberry Crepe"), ("ST3-005", "Blackberry")):
    register(_id, activates=[Ability(
        _name, once_per_turn=True, tag="damage", sacrifice=True,
        can=lambda g, p, src: bool(p.support) and bool(opp_cookies(g, p)),
        run=lambda g, p, src: support_to_trash(g, p) and ping(g, p, src, 1))])

# Ancient Healer's Gaze (ST3-016): own LV.2-or-lower Cookie -> support, active
_lv2 = lambda c: c.level <= 2
register("ST3-016", item=Item(
    tag="utility", can=lambda g, p: bool(own_cookies(g, p, _lv2)),
    run=lambda g, p: g.leave_battle(g.choose(p, "own_to_support", own_cookies(g, p, _lv2),
                                             optional=False), "support", rested=False)))

# Aloe Cookie (ST3-010): On Play, GG: top of deck -> support, active
register("ST3-010", on_play=lambda g, p, ck: optional_pay(g, p, (G, G), why="ramp")
         and g.top_to_support(p, rested=False))


# Chili Pepper Cookie (ST3-015): Activate once/turn, support card -> trash: +1 attack this turn
def _chili_run(g, p, src):
    if support_to_trash(g, p):
        g.add_mod(src, "atk_out", 1)


register("ST3-015", activates=[Ability(
    "Chili Pepper", once_per_turn=True, tag="buff", sacrifice=True,
    can=lambda g, p, src: bool(p.support) and not src.rested, run=_chili_run)])

# FLIP Cookies
register("ST3-007", "ST3-011", "ST3-014", flip=FLIP_DISCARD_GAIN_HP)   # Sparkling, Onion, Angel
register("ST3-008", flip=FLIP_DRAW_1)                                  # Spinach

# Vanilla
register("ST3-003", effects=VANILLA)   # GingerBright
register("ST3-013", effects=VANILLA)   # Knight


# Viney Vines (ST3-017): up to 2 opp Cookies take 1 each, then support card -> trash
def _vines(g, p):
    ping(g, p, None, 1, count=2)
    support_to_trash(g, p)


register("ST3-017", item=Item(tag="damage", can=lambda g, p: bool(opp_cookies(g, p)), run=_vines))


# Supreme Whipped Cream (ST3-019): opp Cookie -3 attack damage this turn, then support card -> trash
def _whipped(g, o, attacker, target):
    t = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=attacker)
    if t is not None:
        g.add_mod(t, "atk_out", -3)
    support_to_trash(g, o)


register("ST3-019", trap=Trap(run=_whipped))

# Breath of the Flute (ST3-021): implemented literally; see RULES_NOTES assumption 7
register("ST3-021", trap=Trap(
    can=lambda g, o, a, t: any(ck.owner == o.idx and ck.card.color == G for ck in g.battle_fainted),
    run=lambda g, o, a, t: g.top_to_support(o, rested=True)))


# Guardian Tree's Blessing (ST3-022) stage: Activate, rest: support card -> hand; if so, may draw 1
def _guardian(g, p, src):
    s = g.choose(p, "support_to_hand", p.support, optional=False)
    p.support.remove(s)
    p.hand.append(s.card)
    if g.confirm(p, "draw_optional"):
        g.draw(p, 1)


register("ST3-022", activates=[Ability(
    "Guardian Tree's Blessing", rest_self=True, tag="utility",
    can=lambda g, p, src: bool(p.support), run=_guardian)])

# Lilybell Cookie (BS4-058): Activate once/turn, GG: play a GREEN Cookie from support
_green = lambda c: c.color == G
register("BS4-058", activates=[Ability(
    "Blossoming Lyre", cost=(G, G), once_per_turn=True, tag="develop",
    can=lambda g, p, src: len(p.battle) < 2 and bool(support_cookies(p, _green)),
    run=lambda g, p, src: _play_from_support(g, p, _green))])

# Shining Glitter Cookie (BS7-055): Activate once/turn: play a Cookie from support
register("BS7-055", activates=[Ability(
    "Pink Supercar", once_per_turn=True, tag="develop",
    can=lambda g, p, src: len(p.battle) < 2 and bool(support_cookies(p)),
    run=lambda g, p, src: _play_from_support(g, p))])


# Licorice Cookie (BS7-044): Your Turn, when played from support: rest up to 2 opp support cards
def _licorice(g, p, ck):
    if g.turn_player != p.idx:
        return
    for _ in range(2):
        opts = g.opp(p).active_support()
        s = g.choose(p, "rest_opp_support", opts)
        if s is None:
            break
        s.rested = True


register("BS7-044", on_play_from_support=_licorice)


# Green Tea Mousse Cookie (BS7-046)
def _gtm_support(g, p, ck):
    if p.hand and g.confirm(p, "pay_optional", why="ramp", cost="discard 1"):
        discard(g, p)
        g.top_to_support(p, rested=False)


register("BS7-046", on_play_from_support=_gtm_support,
         attack_then=lambda g, p, a, t: _play_from_support(g, p, lambda c: c.has_kw("arena")))

# Shine Muscat Cookie (BS5-053): On Play, GG: top of deck -> support, rested
register("BS5-053", on_play=lambda g, p, ck: optional_pay(g, p, (G, G), why="ramp")
         and g.top_to_support(p, rested=True))


# Divine Light Crystal (ST3-020): one of your Cookies' HP cannot reach 0 this battle
def _crystal(g, o, attacker, target):
    t = g.choose(o, "protect", own_cookies(g, o), target=target)
    if t is not None:
        g.add_mod(t, "no_zero_hp", 1, battle_only=True)


register("ST3-020", trap=Trap(run=_crystal))
