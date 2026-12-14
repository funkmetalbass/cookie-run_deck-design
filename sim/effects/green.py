"""Cards in my_decks/deck_green_blossom.txt."""
from .base import (VANILLA, Ability, Item, Trap, Flip, FLIP_DISCARD_GAIN_HP, FLIP_DRAW_1, discard,
                   is_arena, opp_cookies, optional_pay, own_cookies, ping, register, support_cookies,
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
    tag="rescue", can=lambda g, p: bool(own_cookies(g, p, _lv2)),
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


# ------------------------------------------------------------------ Green Buttercup deck additions
_arena_cookie = lambda c: is_arena(c)

# FLIP draw 1: Cookiemals, Lilybell (FLIP), Butter Roll, Bell Pepper (see RULES_NOTES 20)
register("BS1-069", "BS10-056", "BS9-051", "P-099", flip=FLIP_DRAW_1)


# Clover Cookie (BS10-058): On Play, cost return 1 support card to hand: put up to 1 GREEN card from
# hand into support, rested
def _clover(g, p, ck):
    if not p.support or not g.confirm(p, "clover_swap"):
        return
    s = g.choose(p, "support_to_hand", p.support, optional=False)
    p.support.remove(s)
    p.hand.append(s.card)
    c = g.choose(p, "hand_to_support", [c for c in p.hand if c.color == G])
    if c is not None:
        p.hand.remove(c)
        from ..engine import SupportCard
        p.support.append(SupportCard(c, rested=True))


register("BS10-058", on_play=_clover)

# E-Z Camera (BS12-046), G: if a Cookie was played from your support area this turn, draw 2
register("BS12-046", item=Item(tag="draw", can=lambda g, p: bool(g.turn_flag(p, "played_from_support")),
                               run=lambda g, p: g.draw(p, 2)))


# Orchestra Hall (BS12-048) stage: Activate, rest: play an Arena Cookie from support; if you did,
# optional G: rest 1 opp support card
def _orchestra(g, p, src):
    if _play_from_support(g, p, _arena_cookie) is not None:
        opts = g.opp(p).active_support()
        if opts and optional_pay(g, p, (G,), why="disrupt"):
            g.choose(p, "rest_opp_support", opts, optional=False).rested = True


register("BS12-048", activates=[Ability(
    "Orchestra Hall", rest_self=True, tag="develop",
    can=lambda g, p, src: len(p.battle) < 2 and bool(support_cookies(p, _arena_cookie)), run=_orchestra)])


# Cookie Games Stadium (BS7-065) stage: Activate, rest: play an Arena Cookie from support; if you did, draw 1
def _stadium(g, p, src):
    if _play_from_support(g, p, _arena_cookie) is not None:
        g.draw(p, 1)


register("BS7-065", activates=[Ability(
    "Cookie Games Stadium", rest_self=True, tag="develop",
    can=lambda g, p, src: len(p.battle) < 2 and bool(support_cookies(p, _arena_cookie)), run=_stadium)])


# Mint Choco Cookie (BS7-051): Activate once/turn, cost Arena support card -> trash: view 3, put up to
# 1 into support rested, rest to trash
def _mint_green(g, p, src):
    s = g.choose(p, "support_to_trash", [x for x in p.support if is_arena(x.card)], optional=False)
    p.support.remove(s)
    p.trash.append(s.card)
    seen = g.view_top(p, 3)
    pick = g.choose(p, "view_pick", seen)
    rest = list(seen)
    if pick is not None:
        rest.remove(pick)
        from ..engine import SupportCard
        p.support.append(SupportCard(pick, rested=True))
    p.trash.extend(rest)
    g.end_view(p)


register("BS7-051", activates=[Ability(
    "A light piece", once_per_turn=True, tag="ramp",
    can=lambda g, p, src: any(is_arena(x.card) for x in p.support), run=_mint_green)])


# Choco Drizzle Cookie (BS7-059): played from support -> ping 2. Attack Then, cost support -> trash:
# your GREEN LV.2- Cookie -> support, active
def _drizzle_then(g, p, attacker, target):
    opts = own_cookies(g, p, lambda c: c.card.color == G and c.level <= 2)
    if opts and p.support and g.confirm(p, "pay_optional", why="recycle", cost="support card to trash"):
        t = g.choose(p, "own_to_support", opts)
        if t is not None:
            support_to_trash(g, p)
            if t in p.battle:
                g.leave_battle(t, "support", rested=False)


register("BS7-059", on_play_from_support=lambda g, p, ck: opp_cookies(g, p) and ping(g, p, ck, 2),
         attack_then=_drizzle_then)

# Custard Cookie III (BS7-060): played from support -> draw 1
register("BS7-060", on_play_from_support=lambda g, p, ck: g.draw(p, 1))

# Plantain Cookie (BS7-062) FLIP: if hand 5- and a GREEN Arena Cookie in battle, draw 2
register("BS7-062", flip=Flip(
    can=lambda g, p, host: len(p.hand) <= 5 and any(c.card.color == G and is_arena(c.card) for c in p.battle),
    run=lambda g, p, host: g.draw(p, 2)))


# Cookie Windmill (BS7-064) trap, G: opp Cookie -1 attack; Then, cost support -> trash: Cookie from trash
# -> support, rested
def _windmill(g, o, a, t):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -1)
    cookies = [x for x in o.trash if x.is_cookie]
    if o.support and cookies and g.confirm(o, "pay_optional", why="ramp", cost="support card to trash"):
        support_to_trash(g, o)
        cookies = [x for x in o.trash if x.is_cookie]
        pick = g.choose(o, "trash_to_support", cookies, optional=False)
        o.trash.remove(pick)
        from ..engine import SupportCard
        o.support.append(SupportCard(pick, rested=True))


register("BS7-064", trap=Trap(run=_windmill))

# Rosemary Cookie (P-072): On Play, GG: top of deck -> support, active
register("P-072", on_play=lambda g, p, ck: optional_pay(g, p, (G, G), why="ramp")
         and g.top_to_support(p, rested=False))
