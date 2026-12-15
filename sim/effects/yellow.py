"""Yellow cards: those in my_decks/deck_yellow_latte.txt plus tested candidates."""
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


# ------------------------------------------------------------------ candidates for rebuilding Yellow (deck_yellow_latte)
from .base import Item as _Item, Reaction  # noqa: E402,F401

for _id in ("BS6-026", "BS1-027", "BS10-029", "BS3-034", "BS9-039", "BS4-037", "BS13-020"):
    register(_id, effects=VANILLA)   # Skater, Ice Juggler, Milk (L2), Sparkling (L2), Choco Bar, Rebel, Garae Rice Cake

register("ST7-012", "BS8-044", blocker=Blocker(cost=(Y,)))       # Churro (L1), Pistachio (L1) Blockers
register("BS4-027", blocker=Blocker(rest_self=True))             # Moon Rabbit (L2): Blocker by resting itself

_y_lv2_in_break = lambda p: any(c.is_cookie and _yellow(c) and c.level >= 2 for c in p.break_area)
# Coffee Candy (BS6-038): attack Then, if a YELLOW LV.2+ Cookie is in your break area, ping 1
register("BS6-038", attack_then=lambda g, p, a, t: _y_lv2_in_break(p) and ping(g, p, a, 1))


# Milk Cookie (BS5-036): Activate, Y + rest + discard 1: opp LV.1 Cookie without 【Skill】 faints
def _milk5(g, p, src):
    discard(g, p)
    t = g.choose(p, "remove_opp", opp_cookies(g, p, lambda c: c.level == 1 and not c.card.has_skill))
    if t is not None:
        remove_cookie(g, g.opp(p), t, "break")


register("BS5-036", activates=[Ability(
    "Fortified Shield", cost=(Y,), rest_self=True, tag="removal",
    can=lambda g, p, src: bool(p.hand) and bool(opp_cookies(g, p, lambda c: c.level == 1 and not c.card.has_skill)),
    run=_milk5)])

# Banana Cookie (BS10-027): Activate once/turn, YY: one of your Cookies +1 HP
register("BS10-027", activates=[Ability(
    "Hula Hoop", cost=(Y, Y), once_per_turn=True, tag="utility",
    can=lambda g, p, src: any(c.remaining_hp < c.card.hp for c in p.battle),
    run=lambda g, p, src: g.gain_hp(g.choose(p, "protect", p.battle, optional=False), 1))])


# Churro Cookie (BS4-039, L2): attack Then, if this Cookie has 2+ HP left, opp LV.1 Cookie takes 2
register("BS4-039", attack_then=lambda g, p, a, t: a.remaining_hp >= 2
         and ping(g, p, a, 2, pred=lambda c: c.level == 1))

# Ginseng Cookie (BS10-035): On Play, if your break area LV is higher than the opponent's, +1 HP
register("BS10-035", on_play=lambda g, p, ck: p.break_level > g.opp(p).break_level and g.gain_hp(ck, 1))

# Stardust Cookie (P-009, L3, 6 HP): attack Then, if your break area LV is higher than the opponent's, ping 1
register("P-009", attack_then=lambda g, p, a, t: p.break_level > g.opp(p).break_level and ping(g, p, a, 1))


# Roguefort Cookie (ST2-001, L3, 6 HP): On Play, Y: the opponent discards 1 card (their choice)
def _roguefort(g, p, ck):
    o = g.opp(p)
    if o.hand and optional_pay(g, p, (Y,), why="disrupt"):
        discard(g, o)


register("ST2-001", on_play=_roguefort)

# Timekeeper Cookie (BS6-031, L3): On Play, Y: ping 1 (its attack follow-up is not implemented)
register("BS6-031", on_play=lambda g, p, ck: opp_cookies(g, p) and optional_pay(g, p, (Y,), why="ping")
         and ping(g, p, ck, 1), notes="attack 'Then' text not implemented")


# Latte Cookie (BS1-028, L3): On Play, Y: another of your Cookies +1 HP. Attack Then: if break LV.5+, all opp take 1.
def _latte_play(g, p, ck):
    others = own_cookies(g, p, exclude=ck)
    if others and optional_pay(g, p, (Y,), why="heal"):
        g.gain_hp(g.choose(p, "protect", others, optional=False), 1)


def _latte_then(g, p, attacker, target):
    if p.break_level >= 5:
        for t in list(opp_cookies(g, p)):
            g.deal_damage(t, 1, source=attacker, kind="effect", source_player=p)


register("BS1-028", on_play=_latte_play, attack_then=_latte_then)

# Golden Cheese Cookie (BS8-026, L3): attack Then, if this Cookie has 4 or less HP, +1 HP
register("BS8-026", attack_then=lambda g, p, a, t: a.remaining_hp <= 4 and g.gain_hp(a, 1))


# Traps
def _minus_y(g, o, amount, attacker, pred=None):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o, pred), attacker=attacker)
    if c is not None:
        g.add_mod(c, "atk_out", -amount)
    return c


def _sloth(g, o, a, t):
    c = _minus_y(g, o, 2, a)
    if c is not None and any(x.remaining_hp > x.card.hp for pl in g.players for x in pl.battle):
        g.add_mod(c, "atk_out", -1)


register("BS10-038", trap=Trap(run=_sloth))                                         # Passion Meets Sloth
register("BS11-027", trap=Trap(run=lambda g, o, a, t: [g.add_mod(c, "atk_out", -1) for c in opp_cookies(g, o)]),
         notes="attack-cost increase part not implemented (no effect after the attack is declared)")  # Passion Escaping Paradise
register("BS10-042", trap=Trap(run=lambda g, o, a, t: (_minus_y(g, o, 1, a), o.break_level >= 5 and g.draw(o, 1))))  # Cookie Stuck in Jam
register("ST7-017", trap=Trap(run=lambda g, o, a, t: _minus_y(g, o, 2 if o.break_level >= 4 else 1, a)))  # Vined Cavern


def _jade_deer(g, o, a, t):
    _minus_y(g, o, 1, a)
    c = g.choose(o, "protect", own_cookies(g, o), target=t)
    if c is not None:
        g.gain_hp(c, 1)


register("BS4-042", trap=Trap(run=_jade_deer))                                      # Millennial Jade Deer (trap)
register("ST7-018", trap=Trap(run=lambda g, o, a, t: [g.gain_hp(c, 1) for c in own_cookies(g, o)]))  # Millennial Tree (trap)


def _clever(g, o, a, t):
    _minus_y(g, o, 2, a, pred=lambda c: c.level >= 2)
    g.draw(o, 1)


register("BS6-042", trap=Trap(can=lambda g, o, a, t: sum(c.is_cookie for c in o.break_area) >= 3,
                              run=_clever))                                         # Clever Advice


# Items
def _hourglass(g, p):
    ping(g, p, None, 2)
    g.draw(p, 1)


register("BS6-041", item=_Item(tag="damage", run=_hourglass,
                               can=lambda g, p: sum(c.is_cookie for c in p.break_area) >= 3 and bool(opp_cookies(g, p))))  # Hourglass of Aeternus
register("ST2-018", item=_Item(tag="draw", run=lambda g, p: g.draw(p, 1)))          # Time Travel Ticket (view part skipped)
_y3_in_break = lambda p: sum(1 for c in p.break_area if c.is_cookie and _yellow(c) and c.level == 3)
register("BS4-041", item=_Item(tag="defense", can=lambda g, p: _y3_in_break(p) > 0 and bool(p.battle),
                               run=lambda g, p: g.gain_hp(g.choose(p, "protect", p.battle, optional=False),
                                                          _y3_in_break(p))))       # Millennial Twig
register("BS8-046", item=_Item(tag="defense", can=lambda g, p: bool(own_cookies(g, p, lambda c: c.remaining_hp == 1)),
                               run=lambda g, p: g.gain_hp(g.choose(p, "protect", own_cookies(
                                   g, p, lambda c: c.remaining_hp == 1), optional=False), 1)))  # Surprise! Lassi Jar

# Star Candy Road (BS1-052) stage: Activate, YY + rest: one of your Cookies +1 HP
register("BS1-052", activates=[Ability(
    "Star Candy Road", cost=(Y, Y), rest_self=True, tag="utility",
    can=lambda g, p, src: bool(p.battle),
    run=lambda g, p, src: g.gain_hp(g.choose(p, "protect", p.battle, optional=False), 1))])
