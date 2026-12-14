"""Cards in my_decks/deck_blue_bubbles.txt."""
from .base import (Ability, Item, Reaction, Trap, FLIP_DISCARD_GAIN_HP, FLIP_DRAW_1, Flip, buff_attack,
                   discard, discard_matching, is_arena, opp_cookies, own_cookies, ping, register,
                   remove_cookie)

B = "BLUE"
_blue_arena = lambda c: c.color == B and is_arena(c)


def _has_blue_arena_in_battle(g, p, exclude=None):
    return bool(own_cookies(g, p, lambda c: _blue_arena(c.card), exclude=exclude))


# Bubbles (P-105): Activate once/turn, discard an Arena card: +2 attack this turn.
# Attack Then: draw 2, then put 1 card from hand on top or bottom of deck.
def _bubbles_then(g, p, attacker, target):
    g.draw(p, 2)
    c = g.choose(p, "hand_to_deck", p.hand, optional=False)
    p.hand.remove(c)
    if g.confirm(p, "put_on_top", card=c):
        p.deck.append(c)
    else:
        p.deck.insert(0, c)


register("P-105", attack_then=_bubbles_then, activates=[Ability(
    "Bubbles", once_per_turn=True, tag="buff",
    can=lambda g, p, src: any(is_arena(c) for c in p.hand) and not src.rested,
    run=lambda g, p, src: discard_matching(g, p, is_arena) and g.add_mod(src, "atk_out", 2))])


# Raspberry Mousse (BS7-070): attack Then, cost: another BLUE Arena LV.2- Cookie (not Raspberry) -> deck bottom: draw 1
def _raspberry_then(g, p, attacker, target):
    opts = own_cookies(g, p, lambda c: _blue_arena(c.card) and c.level <= 2
                       and c.card.name != "Raspberry Mousse Cookie", exclude=attacker)
    if opts:
        m = g.choose(p, "sacrifice_own", opts)
        if m is not None:
            remove_cookie(g, p, m, "deck_bottom")
            g.draw(p, 1)


register("BS7-070", attack_then=_raspberry_then)


# Cream Soda (BS7-079): once/turn, when opp Cookie attacks, discard 1: opp Cookie -1 attack this turn
def _soda(g, p, ck, attacker, target):
    discard(g, p)
    t = g.choose(p, "debuff_attack", opp_cookies(g, p), attacker=attacker)
    if t is not None:
        g.add_mod(t, "atk_out", -1)


register("BS7-079", reaction=Reaction(once_per_turn=True, can=lambda g, p, ck, a, t: bool(p.hand), run=_soda))

# Laurel (BS7-074): On Play, if 3 or fewer cards in hand, draw 2
register("BS7-074", on_play=lambda g, p, ck: len(p.hand) <= 3 and g.draw(p, 2))


# Cherry Cola (BS7-076): Activate, if another BLUE Arena Cookie in battle: this -> deck bottom, draw 1
def _cola(g, p, src):
    remove_cookie(g, p, src, "deck_bottom")
    g.draw(p, 1)


register("BS7-076", activates=[Ability(
    "Cherry Cola", tag="cycle", can=lambda g, p, src: _has_blue_arena_in_battle(g, p, exclude=src), run=_cola)])


# White Choco (BS7-083): when your turn ends, if hand 5- and another Arena Cookie in battle, draw 1
def _white_choco_end(g, p, ck):
    if len(p.hand) <= 5 and own_cookies(g, p, lambda c: is_arena(c.card), exclude=ck):
        g.draw(p, 1)


register("BS7-083", on_turn_end=_white_choco_end)


# Rose (BS7-075): when it faints, discard an Arena Cookie: draw 2
def _rose_faint(g, p, ck):
    pred = lambda c: c.is_cookie and is_arena(c)
    if any(pred(c) for c in p.hand) and g.confirm(p, "pay_optional", why="draw", cost="discard Arena Cookie"):
        discard_matching(g, p, pred)
        g.draw(p, 2)


register("BS7-075", on_faint=_rose_faint)


# Marbleberry (BS12-057): On Play, discard a BLUE Arena card: opp LV.2- Cookie -> bottom of their deck
def _marble(g, p, ck):
    opts = opp_cookies(g, p, lambda c: c.level <= 2)
    if opts and any(_blue_arena(c) for c in p.hand) and g.confirm(p, "pay_optional", why="remove",
                                                                   cost="discard Blue Arena card"):
        discard_matching(g, p, _blue_arena)
        t = g.choose(p, "remove_opp", opts)
        if t is not None:
            remove_cookie(g, g.opp(p), t, "deck_bottom")


register("BS12-057", on_play=_marble)


# Dark Choco (BS7-067): Activate once/turn, B: if hand 5-, set this active.
# Attack Then, discard an Arena card: opp LV.2+ Cookie takes 2.
def _dchoco_then(g, p, attacker, target):
    opts = opp_cookies(g, p, lambda c: c.level >= 2)
    if opts and any(is_arena(c) for c in p.hand) and g.confirm(p, "pay_optional", why="ping",
                                                                cost="discard Arena card"):
        discard_matching(g, p, is_arena)
        ping(g, p, attacker, 2, pred=lambda c: c.level >= 2)


def _dchoco_untap(g, p, src):
    src.rested = False


register("BS7-067", attack_then=_dchoco_then, activates=[Ability(
    "Dark Choco", cost=(B,), once_per_turn=True, tag="untap",
    can=lambda g, p, src: src.rested and len(p.hand) <= 5, run=_dchoco_untap)])


# FLIP Cookies
def _ice_mint(g, p, host):
    if len(p.hand) <= 5 and _has_blue_arena_in_battle(g, p):
        g.draw(p, 2)


register("BS7-072", flip=Flip(run=_ice_mint))                            # Ice Mint
register("BS7-078", flip=Flip(                                           # Frostrock
    can=lambda g, p, host: _has_blue_arena_in_battle(g, p) and host.level >= 2,
    run=lambda g, p, host: g.gain_hp(host, 1)))
register("ST4-014", "P-085", flip=FLIP_DRAW_1)                           # Skating Queen, Tropical Pop
register("ST4-009", flip=FLIP_DISCARD_GAIN_HP)                           # Ice Candy

# The Sunblade (BS7-084): B + discard 2: your Cookie +2 attack this turn
register("BS7-084", item=Item(tag="buff", can=lambda g, p: len(p.hand) >= 3 and bool(p.battle),
                              run=lambda g, p: discard(g, p, 2) and buff_attack(g, p, 2)))

# Temple of the Sun Central Arena (BS7-086): Activate, rest + discard a BLUE Arena card: draw 1
register("BS7-086", activates=[Ability(
    "Temple", rest_self=True, tag="cycle",
    can=lambda g, p, src: any(_blue_arena(c) for c in p.hand),
    run=lambda g, p, src: discard_matching(g, p, _blue_arena) and g.draw(p, 1))])


# Fallen Ice Statue (ST4-021) trap: opp Cookie -2 attack, then may draw 1
def _statue(g, o, a, t):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -2)
    if g.confirm(o, "draw_optional"):
        g.draw(o, 1)


register("ST4-021", trap=Trap(run=_statue))

# Lucky Pearls (ST4-018): draw up to 2
register("ST4-018", item=Item(tag="draw", run=lambda g, p: g.draw(p, 2)))


# Octo-Ink Spray (ST4-020) trap: discard 2: opp Cookie -3 attack
def _octo(g, o, a, t):
    discard(g, o, 2)
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -3)


register("ST4-020", trap=Trap(can=lambda g, o, a, t: len(o.hand) >= 3, run=_octo))
