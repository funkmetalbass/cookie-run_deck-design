"""Cards in my_decks/deck_yellow_eclair.txt."""
from .base import (VANILLA, Ability, Blocker, Item, Trap, FLIP_DISCARD_GAIN_HP, FLIP_DRAW_1, Flip,
                   discard, discard_matching, flip_attack, opp_cookies, optional_pay, own_cookies,
                   ping, play_from, register, remove_cookie)

Y = "YELLOW"
_yellow = lambda c: c.color == Y
_flip_cookie = lambda c: c.type == "FLIP"


def _break_cookies(p, pred):
    return [c for c in p.break_area if c.is_cookie and pred(c)]


# Marshmallow Cookie (BS1-031): Blocker, cost Y
register("BS1-031", blocker=Blocker(cost=(Y,)))


# Sauna Egg (P-071) / Spinach (BS6-032): Activate once/turn, [Y +] Cookie from hand to break area: draw 2
def _hand_cookie_to_break(g, p, src):
    c = g.choose(p, "hand_to_break", [c for c in p.hand if c.is_cookie], optional=False)
    p.hand.remove(c)
    p.break_area.append(c)
    g.check_defeat()
    g.draw(p, 2)


_has_hand_cookie = lambda g, p, src: any(c.is_cookie for c in p.hand)
register("P-071", activates=[Ability("Sauna Egg", cost=(Y,), once_per_turn=True, tag="draw_risky",
                                     can=_has_hand_cookie, run=_hand_cookie_to_break)])
register("BS6-032", activates=[Ability("Veggies", once_per_turn=True, tag="draw_risky",
                                       can=_has_hand_cookie, run=_hand_cookie_to_break)])


# Cream Ferret Cookie (P-097): when it faints, discard a FLIP Cookie: draw 2
def _ferret_faint(g, p, ck):
    if any(_flip_cookie(c) for c in p.hand) and g.confirm(p, "pay_optional", why="draw", cost="discard FLIP"):
        discard_matching(g, p, _flip_cookie)
        g.draw(p, 2)


register("P-097", on_faint=_ferret_faint)


# Olive Cookie (BS3-036): On Play, select 1 of your other YELLOW Cookies -> break area, then draw 2
def _olive(g, p, ck):
    opts = own_cookies(g, p, lambda c: _yellow(c.card), exclude=ck)
    if opts:
        t = g.choose(p, "sacrifice_own", opts, optional=False)
        remove_cookie(g, p, t, "break")
    g.draw(p, 2)


register("BS3-036", on_play=_olive,
         notes="'Select 1' is mandatory when another Yellow Cookie is present; the draw always happens.")

# Zombie Cookie (P-139): On Play, if a LV.3 Cookie is in your break area, +1 HP
register("P-139", on_play=lambda g, p, ck: any(c.level == 3 for c in p.break_area) and g.gain_hp(ck, 1))

register("BS1-032", effects=VANILLA)   # Banana


# Snake Fruit (BS1-036): On Play, YY: play a YELLOW LV.1 Cookie from your break area
def _snake(g, p, ck):
    opts = _break_cookies(p, lambda c: _yellow(c) and c.level == 1)
    if opts and len(p.battle) < 2 and optional_pay(g, p, (Y, Y), why="revive"):
        play_from(g, p, opts, "break")


register("BS1-036", on_play=_snake)

# Wizard Cookie (BS11-026): Activate once/turn, Y + discard a FLIP Cookie: ping 1
register("BS11-026", activates=[Ability(
    "Powerful Incantation", cost=(Y,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: any(_flip_cookie(c) for c in p.hand) and bool(opp_cookies(g, p)),
    run=lambda g, p, src: discard_matching(g, p, _flip_cookie) and ping(g, p, src, 1))])


# Okchun Cookie (BS4-035): when it faints, optional Y: play a YELLOW LV.1 Cookie from break area
def _okchun_faint(g, p, ck):
    opts = _break_cookies(p, lambda c: _yellow(c) and c.level == 1)
    if opts and len(p.battle) < 2 and optional_pay(g, p, (Y,), why="revive"):
        play_from(g, p, opts, "break")


register("BS4-035", on_faint=_okchun_faint)


# Eclair Cookie (ST2-008): On Play, YY: a LV.1 card from your break area -> trash
def _eclair(g, p, ck):
    opts = _break_cookies(p, lambda c: c.level == 1)
    if opts and optional_pay(g, p, (Y, Y), why="clean_break"):
        c = g.choose(p, "break_to_trash", opts, optional=False)
        p.break_area.remove(c)
        p.trash.append(c)


register("ST2-008", on_play=_eclair)


# Millennial Tree (BS4-038): On Play, Y: play YELLOW LV.2-or-lower Cookie from break area.
# Attack Then: if another YELLOW Cookie is in your battle area, ping 1.
def _tree_play(g, p, ck):
    opts = _break_cookies(p, lambda c: _yellow(c) and c.level <= 2)
    if opts and len(p.battle) < 2 and optional_pay(g, p, (Y,), why="revive"):
        play_from(g, p, opts, "break")


def _tree_then(g, p, attacker, target):
    if own_cookies(g, p, lambda c: _yellow(c.card), exclude=attacker):
        ping(g, p, attacker, 1)


register("BS4-038", on_play=_tree_play, attack_then=_tree_then)


# Timekeeper (BS1-037): On Play, discard 1 + YY: LV.2-or-lower Cookie from break area -> trash.
# Attack Then, optional Y: opp LV.1 Cookie -> their break area.
def _timekeeper_play(g, p, ck):
    opts = _break_cookies(p, lambda c: c.level <= 2)
    if opts and p.hand and g.can_pay(p, (Y, Y)) and g.confirm(p, "pay_optional", why="clean_break",
                                                               cost="discard 1 + YY"):
        discard(g, p)
        g.pay(p, (Y, Y))
        c = g.choose(p, "break_to_trash", opts, optional=False)
        p.break_area.remove(c)
        p.trash.append(c)


def _timekeeper_then(g, p, attacker, target):
    opts = opp_cookies(g, p, lambda c: c.level == 1)
    if opts and optional_pay(g, p, (Y,), why="remove"):
        t = g.choose(p, "remove_opp", opts)
        if t is not None:
            remove_cookie(g, g.opp(p), t, "break")


register("BS1-037", on_play=_timekeeper_play, attack_then=_timekeeper_then)


# Stormbringer (BS4-026): On Play, YY: if opp break LV.5-, opp LV.2-or-lower Cookie -> their break.
# Attack Then, optional Y: if your break LV.3+, ping 2.
def _storm_play(g, p, ck):
    o = g.opp(p)
    opts = opp_cookies(g, p, lambda c: c.level <= 2)
    if o.break_level <= 5 and opts and optional_pay(g, p, (Y, Y), why="remove"):
        t = g.choose(p, "remove_opp", opts)
        if t is not None:
            remove_cookie(g, o, t, "break")


def _storm_then(g, p, attacker, target):
    if p.break_level >= 3 and opp_cookies(g, p) and optional_pay(g, p, (Y,), why="ping"):
        ping(g, p, attacker, 2)


register("BS4-026", on_play=_storm_play, attack_then=_storm_then)

# FLIP Cookies
register("ST2-007", flip=FLIP_DRAW_1)                         # Chestnut
register("P-081", flip=FLIP_DISCARD_GAIN_HP)                  # Fettuccine Cake Hound


def _yoga_flip(g, p, host):
    g.draw(p, 1)
    if g.turn_player == p.idx:
        t = g.choose(p, "set_active", [c for c in p.battle if c.rested])
        if t is not None:
            t.rested = False


register("BS9-032", flip=Flip(run=_yoga_flip))                # Yoga Cookie (FLIP)

# Wizard Cookie (P-057): On Play, +2 HP if 2+ LV.3 Cookies in break area; FLIP repeats its attack
register("P-057", flip=flip_attack((Y, Y), 2),
         on_play=lambda g, p, ck: sum(c.level == 3 for c in p.break_area) >= 2 and g.gain_hp(ck, 2))


# Traps
def _vita(g, o, a, t):
    c = g.choose(o, "protect", own_cookies(g, o), target=t)
    if c is not None:
        g.gain_hp(c, 1)


register("BS1-051", trap=Trap(run=_vita))                     # Super-Vita Jelly Bar


def _key_shield(g, o, a, t):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -3)


register("ST2-020", trap=Trap(can=lambda g, o, a, t: o.break_level >= 5, run=_key_shield))  # Winding Key Shield


# Tropical Slushie (BS1-049): 1 damage per YELLOW LV.2+ Cookie in your break area, to 1 opp Cookie
def _slushie_n(p):
    return sum(1 for c in p.break_area if c.is_cookie and _yellow(c) and c.level >= 2)


register("BS1-049", item=Item(tag="damage",
                              can=lambda g, p: _slushie_n(p) > 0 and bool(opp_cookies(g, p)),
                              run=lambda g, p: ping(g, p, None, _slushie_n(p))))
