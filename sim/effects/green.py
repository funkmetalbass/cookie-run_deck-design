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


# ------------------------------------------------------------------ candidates for rebuilding Green Buttercup
for _id in ("BS11-037", "BS1-060", "BS5-062", "BS7-047", "BS3-059", "BS7-052", "BS13-046", "BS12-039"):
    register(_id, effects=VANILLA)   # Bellflower, Butterbear, Pumpkin, Moon Rabbit, Onion, Vampire, White Ghost, Melon Soda

# Cherry Ball Cookie (BS6-053): attack Then, if exactly 5 cards in your support area, +1 HP
register("BS6-053", attack_then=lambda g, p, a, t: len(p.support) == 5 and g.gain_hp(a, 1))

# Lemon Cookie (BS6-047): +3 attack damage while your support area has 5 or fewer cards
register("BS6-047", atk_bonus=lambda g, p, ck: 3 if len(p.support) <= 5 else 0)


# Apple Cookie (BS6-059): attack Then, if exactly 5 support cards, may return this Cookie to hand
def _apple_then(g, p, attacker, target):
    if len(p.support) == 5 and attacker.remaining_hp <= 1 and g.confirm(p, "return_to_hand"):
        g.leave_battle(attacker, "hand")


register("BS6-059", attack_then=_apple_then)


# Mint Choco Cookie (BS12-054, Arena): Activate once/turn, support card -> trash: Cookie trash -> support rested
def _mint12(g, p, src):
    support_to_trash(g, p)
    cookies = [c for c in p.trash if c.is_cookie]
    if cookies:
        pick = g.choose(p, "trash_to_support", cookies, optional=False)
        p.trash.remove(pick)
        from ..engine import SupportCard
        p.support.append(SupportCard(pick, rested=True))


register("BS12-054", activates=[Ability(
    "Violin Solo", once_per_turn=True, tag="utility",
    can=lambda g, p, src: bool(p.support) and any(c.is_cookie for c in p.trash), run=_mint12)])


# Kiwi Cookie (BS6-058): On Play, if your support has 2+ fewer cards than opp's, all opp Cookies take 2
def _kiwi(g, p, ck):
    if len(p.support) + 2 <= len(g.opp(p).support):
        for t in list(opp_cookies(g, p)):
            g.deal_damage(t, 2, source=ck, kind="effect", source_player=p)


register("BS6-058", on_play=_kiwi)


# Purple Yam Cookie (BS5-059): On Play, opp rested LV.2- Cookie takes 2.
# Attack Then, cost return 1 support card to hand: draw 1.
def _yam_then(g, p, attacker, target):
    if p.support and g.confirm(p, "pay_optional", why="draw", cost="support card to hand"):
        s = g.choose(p, "support_to_hand", p.support, optional=False)
        p.support.remove(s)
        p.hand.append(s.card)
        g.draw(p, 1)


register("BS5-059", attack_then=_yam_then,
         on_play=lambda g, p, ck: ping(g, p, ck, 2, pred=lambda c: c.rested and c.level <= 2))


# Blue Lily Cookie (BS1-054): On Play, cost support card -> trash: all opp Cookies take 1
def _blue_lily(g, p, ck):
    if p.support and opp_cookies(g, p) and g.confirm(p, "pay_optional", why="ping", cost="support card to trash"):
        support_to_trash(g, p)
        for t in list(opp_cookies(g, p)):
            g.deal_damage(t, 1, source=ck, kind="effect", source_player=p)


register("BS1-054", on_play=_blue_lily)


# Snake Fruit Cookie (BS5-054): once/turn when opp attacks, G + support card -> trash: opp Cookie -2 attack
def _snake_rx(g, p, ck, attacker, target):
    support_to_trash(g, p)
    t = g.choose(p, "debuff_attack", opp_cookies(g, p), attacker=attacker)
    if t is not None:
        g.add_mod(t, "atk_out", -2)


from .base import Reaction  # noqa: E402
register("BS5-054", reaction=Reaction(cost=(G,), once_per_turn=True,
                                      can=lambda g, p, ck, a, t: len(p.support) >= 2, run=_snake_rx))


# Traps
def _minus(g, o, amount, attacker):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=attacker)
    if c is not None:
        g.add_mod(c, "atk_out", -amount)
    return c


def _first_aid(g, o, a, t):
    _minus(g, o, 3, a)
    rested = [s for s in o.support if s.rested]
    if rested:
        rested[0].rested = False


register("BS1-077", trap=Trap(run=_first_aid))                                   # Tasty First Aid Kit


def _apathy(g, o, a, t):
    c = _minus(g, o, 2, a)
    if c is not None and len(o.support) + 2 <= len(g.opp(o).support):
        g.add_mod(c, "atk_out", -1)


register("BS11-046", trap=Trap(run=_apathy))                                     # Awakened Apathy


def _harmony(g, o, a, t):
    _minus(g, o, 2, a)
    if len(o.support) >= 7:
        g.draw(o, 1)


register("BS12-047", trap=Trap(run=_harmony))                                    # Beautiful Harmony


def _puppet(g, o, a, t):
    for c in list(opp_cookies(g, o)):
        g.add_mod(c, "atk_out", -1)
    if len(o.support) >= 5:
        g.draw(o, 2)
        discard(g, o)


register("BS3-070", trap=Trap(run=_puppet))                                      # Puppet Theater of Chaos


def _faerie_music(g, p):
    g.draw(p, 2)
    if len(p.support) <= 6:
        rested = [s for s in p.support if s.rested]
        if rested:
            rested[0].rested = False


register("BS3-067", item=Item(tag="draw", run=_faerie_music))                    # Faerie Kingdom's Music

from .base import Blocker  # noqa: E402
register("BS6-049", "BS1-065", effects=VANILLA)          # Banana, Plum
register("ST8-011", "BS1-062", "BS8-056", blocker=Blocker(cost=(G,)))   # Kiwi, Tea Knight, Spicy Dumpling King

# Werewolf Cookie (BS5-057): Activate once/turn, support card -> trash: +1 HP
register("BS5-057", activates=[Ability(
    "Don't come near!", once_per_turn=True, tag="utility", sacrifice=True,
    can=lambda g, p, src: bool(p.support), run=lambda g, p, src: support_to_trash(g, p) and g.gain_hp(src, 1))])


# ------------------------------------------------------------------ Buttercup enablers
# Melon Soda Cookie (P-167): On Play, play a GREEN Cookie from support. Attack Then, if a Cookie was
# played from your support area this turn, draw 1.
register("P-167", on_play=lambda g, p, ck: _play_from_support(g, p, _green),
         attack_then=lambda g, p, a, t: g.turn_flag(p, "played_from_support") and g.draw(p, 1))

# Meat Dumpling King (BS8-051): when it faints, play a Cookie from support
register("BS8-051", on_faint=lambda g, p, ck: _play_from_support(g, p))


# Gim Cookie (BS8-053): On Play, set up to 1 GREEN support card active
def _gim(g, p, ck):
    rested = [s for s in p.support if s.rested and s.card.color == G]
    if rested:
        rested[0].rested = False


register("BS8-053", on_play=_gim)


# Black Lemonade Cookie (BS7-054): On Play, cost return 1 support card to hand: put up to 1 card from
# hand into support, rested
def _lemonade(g, p, ck):
    if not p.support or not g.confirm(p, "clover_swap"):
        return
    s = g.choose(p, "support_to_hand", p.support, optional=False)
    p.support.remove(s)
    p.hand.append(s.card)
    c = g.choose(p, "hand_to_support", p.hand)
    if c is not None:
        p.hand.remove(c)
        from ..engine import SupportCard
        p.support.append(SupportCard(c, rested=True))


register("BS7-054", on_play=_lemonade)

# Shine Muscat Cookie (P-114, Arena): played from support -> top of deck to support rested, and ping 1
def _muscat114(g, p, ck):
    g.top_to_support(p, rested=True)
    if opp_cookies(g, p):
        ping(g, p, ck, 1)


register("P-114", on_play_from_support=_muscat114)


# Cocoa Cookie (BS12-052, Arena): played from support, discard 1: ping 1
def _cocoa(g, p, ck):
    if p.hand and opp_cookies(g, p) and g.confirm(p, "pay_optional", why="ping", cost="discard 1"):
        discard(g, p)
        ping(g, p, ck, 1)


register("BS12-052", on_play_from_support=_cocoa)


# ------------------------------------------------------------------ slot openers for the Buttercup loop
# Yeast Spores (BS10-059): Activate, G + support card -> trash: this Cookie -> support, rested
def _yeast(g, p, src):
    support_to_trash(g, p)
    g.leave_battle(src, "support", rested=True)


register("BS10-059", activates=[Ability(
    "Yeast Spores", cost=(G,), tag="slot",
    can=lambda g, p, src: len(p.support) >= 2, run=_yeast)])


# Mercurial Knight Cookie (BS10-071): Activate, GG + return a GREEN Cookie from support to hand:
# this Cookie -> support, rested. Attack Then, optional GG: if support 5-, top of deck -> support rested.
def _mercurial(g, p, src):
    opts = [s for s in p.support if s.card.is_cookie and s.card.color == G]
    s = g.choose(p, "support_to_hand", opts, optional=False)
    p.support.remove(s)
    p.hand.append(s.card)
    g.leave_battle(src, "support", rested=True)


def _mercurial_then(g, p, attacker, target):
    if len(p.support) <= 5 and optional_pay(g, p, (G, G), why="ramp"):
        g.top_to_support(p, rested=True)


register("BS10-071", attack_then=_mercurial_then, activates=[Ability(
    "Mercurial Knight", cost=(G, G), tag="slot",
    can=lambda g, p, src: any(s.card.is_cookie and s.card.color == G for s in p.support), run=_mercurial)])


# ------------------------------------------------------------------ green power candidates (Buttercup revamp)
register("BS1-061", effects=VANILLA)                                 # Peach Cookie (NNN 3)


def _return_green_support(g, p, n):
    for _ in range(n):
        opts = [s for s in p.support if s.card.color == G]
        s = g.choose(p, "support_to_hand", opts, optional=False)
        p.support.remove(s)
        p.hand.append(s.card)


# Mystic Flour Cookie (BS11-053, Beast): Activate once/turn, G: every opp Cookie with 5+ HP loses its top
# HP card. Attack Then: if you have fewer support cards than the opponent, may trash this Cookie to put the
# top of your deck into support rested (a damaged Mystic Flour leaves without giving break levels).
def _mf11_then(g, p, attacker, target):
    if len(p.support) < len(g.opp(p).support) and attacker in p.battle and g.confirm(
            p, "self_trash_ramp", ck=attacker):
        g.leave_battle(attacker, "trash")
        g.top_to_support(p, rested=True)


register("BS11-053", attack_then=_mf11_then, activates=[Ability(
    "Mystic Flour", cost=(G,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: bool(opp_cookies(g, p, lambda c: c.remaining_hp >= 5)),
    run=lambda g, p, src: [g.hp_to_trash(t, 1) for t in list(opp_cookies(g, p, lambda c: c.remaining_hp >= 5))])])


# Mystic Flour Cookie (BS8-059, LV.3): Activate once/turn, G + return 2 GREEN support cards to hand: if no other
# Mystic Flour is in your battle area, each opp Cookie loses its top 2 HP cards
def _mf8(g, p, src):
    _return_green_support(g, p, 2)
    if not any(c is not src and c.card.name == "Mystic Flour Cookie" for c in p.battle):
        for t in list(opp_cookies(g, p)):
            g.hp_to_trash(t, 2)


register("BS8-059", activates=[Ability(
    "Mystic Flour (BS8)", cost=(G,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: sum(s.card.color == G for s in p.support) >= 3 and bool(opp_cookies(g, p)), run=_mf8)])


# Peach Blossom Cookie (BS8-060): Activate once/turn, return 1 GREEN support card to hand: +1 HP to one of
# yours, or 1 damage to an opp Cookie
def _peach_blossom(g, p, src):
    _return_green_support(g, p, 1)
    finish = opp_cookies(g, p, lambda c: c.remaining_hp == 1)
    hurt = own_cookies(g, p, lambda c: c.remaining_hp <= 2)
    if finish or not hurt:
        ping(g, p, src, 1)
    else:
        g.gain_hp(g.choose(p, "protect", hurt, optional=False), 1)


register("BS8-060", activates=[Ability(
    "Peach Blossom", once_per_turn=True, tag="damage",
    can=lambda g, p, src: sum(s.card.color == G for s in p.support) >= 2 and bool(opp_cookies(g, p)),
    run=_peach_blossom)])


# Kumiho Cookie (BS12-053, Arena, LV.3): once/turn when opp attacks, support card -> trash: -2 attack.
# Attack Then: if all your support cards are rested, every opp Cookie takes 1.
def _kumiho_rx(g, p, ck, attacker, target):
    support_to_trash(g, p)
    t = g.choose(p, "debuff_attack", opp_cookies(g, p), attacker=attacker)
    if t is not None:
        g.add_mod(t, "atk_out", -2)


def _kumiho_then(g, p, attacker, target):
    if p.support and all(s.rested for s in p.support):
        for t in list(opp_cookies(g, p)):
            g.deal_damage(t, 1, source=attacker, kind="effect", source_player=p)


register("BS12-053", reaction=Reaction(once_per_turn=True, can=lambda g, p, ck, a, t: len(p.support) >= 2,
                                       run=_kumiho_rx), attack_then=_kumiho_then)


# Wind Archer Cookie (ST8-005, LV.3): Activate once/turn: if hand 5- and an Item was used this turn, draw 1.
# Attack Then: rest up to 2 support cards; 1 opp Cookie takes that much damage.
def _archer_then(g, p, attacker, target):
    active = [s for s in p.support if not s.rested][:2]
    if active and opp_cookies(g, p) and g.confirm(p, "pay_optional", why="ping", cost="rest support"):
        for s in active:
            s.rested = True
        ping(g, p, attacker, len(active))


register("ST8-005", attack_then=_archer_then, activates=[Ability(
    "Wind Archer", once_per_turn=True, tag="damage",
    can=lambda g, p, src: len(p.hand) <= 5 and bool(g.turn_flag(p, "item_used")),
    run=lambda g, p, src: g.draw(p, 1))])
