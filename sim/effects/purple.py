"""Cards in my_decks/deck_purple_rye.txt."""
from .base import (Ability, Item, Trap, FLIP_DRAW_1, discard, flip_attack, opp_cookies, optional_pay,
                   own_cookies, ping, play_from, register, remove_cookie)

P = "PURPLE"
_purple = lambda c: c.color == P


def _trash_cookies(p, pred):
    return [c for c in p.trash if c.is_cookie and not c.is_extra and not c.has_special_play and pred(c)]


# Yoga Cookie (ST5-007): Activate once/turn, P + discard 1: opp LV.1 Cookie or opp Stage -> trash
def _yoga(g, p, src):
    o = g.opp(p)
    discard(g, p)
    opts = opp_cookies(g, p, lambda c: c.level == 1) + ([o.stage] if o.stage else [])
    t = g.choose(p, "remove_opp", opts, optional=False)
    if t is o.stage:
        o.trash.append(o.stage.card)
        o.stage = None
    else:
        remove_cookie(g, o, t, "trash")


register("ST5-007", activates=[Ability(
    "Yoga", cost=(P,), once_per_turn=True, tag="removal",
    can=lambda g, p, src: bool(p.hand) and (bool(opp_cookies(g, p, lambda c: c.level == 1)) or bool(g.opp(p).stage)),
    run=_yoga)])


# Caramel Arrow (BS8-120): Activate once/turn, discard 1: if 15+ cards in trash, play LV.2+ Cookie from trash
def _caramel(g, p, src):
    discard(g, p)
    if len(p.trash) >= 15:
        play_from(g, p, _trash_cookies(p, lambda c: c.level >= 2), "trash")


register("BS8-120", activates=[Ability(
    "Arrow of Resolution", once_per_turn=True, tag="develop",
    can=lambda g, p, src: bool(p.hand) and len(p.trash) + 1 >= 15 and len(p.battle) < 2
    and bool(_trash_cookies(p, lambda c: c.level >= 2)),
    run=_caramel)])


# Starfruit (BS2-062): On Play, P: you may trash another PURPLE LV.2- Cookie of yours; if so, trash opp LV.2- Cookie
def _starfruit(g, p, ck):
    mine = own_cookies(g, p, lambda c: _purple(c.card) and c.level <= 2, exclude=ck)
    theirs = opp_cookies(g, p, lambda c: c.level <= 2)
    if mine and theirs and optional_pay(g, p, (P,), why="trade"):
        m = g.choose(p, "sacrifice_own", mine)
        if m is not None:
            remove_cookie(g, p, m, "trash")
            t = g.choose(p, "remove_opp", opp_cookies(g, p, lambda c: c.level <= 2))
            if t is not None:
                remove_cookie(g, g.opp(p), t, "trash")


register("BS2-062", on_play=_starfruit)


# Black & White Cake Hound (P-086): Your Turn, when it faints, move it break -> trash; then if opp hand 6+, opp discards 1
def _bw_faint(g, p, ck):
    if g.turn_player != p.idx or ck.card not in p.break_area:
        return
    if g.confirm(p, "pay_optional", why="clean_break", cost="this break -> trash"):
        p.break_area.remove(ck.card)
        p.trash.append(ck.card)
        o = g.opp(p)
        if len(o.hand) >= 6:
            discard(g, o)


register("P-086", on_faint=_bw_faint)

register("ST5-003", flip=FLIP_DRAW_1)                                   # Fig


# Popping Candy (P-069): FLIP repeats its attack; when played from trash, rest opp LV.1 Cookie
def _popping_trash(g, p, ck):
    t = g.choose(p, "rest_opp", opp_cookies(g, p, lambda c: c.level == 1 and not c.rested))
    if t is not None:
        t.rested = True


register("P-069", flip=flip_attack((P,), 1), on_play_from_trash=_popping_trash)


# Angel Cookie (P-061): attack Then, cost return 2 non-Cookie trash cards to deck: this Cookie -> trash.
# FLIP repeats its attack (damage only).
def _angel_then(g, p, attacker, target):
    non_cookies = [c for c in p.trash if not c.is_cookie]
    if len(non_cookies) >= 2 and g.confirm(p, "angel_self_trash"):
        for c in non_cookies[:2]:
            p.trash.remove(c)
            p.deck.append(c)
        g.rng.shuffle(p.deck)
        remove_cookie(g, p, attacker, "trash")


register("P-061", flip=flip_attack((P, P), 1), attack_then=_angel_then)


# Black Forest (P-135): Activate once/turn: mill 2. Attack Then, cost mill 3: draw 1, discard 1.
def _bf_then(g, p, attacker, target):
    if g.confirm(p, "pay_optional", why="loot", cost="mill 3"):
        g.mill(p, 3)
        g.draw(p, 1)
        discard(g, p)


register("P-135", attack_then=_bf_then, activates=[Ability(
    "Black Forest", once_per_turn=True, tag="mill", run=lambda g, p, src: g.mill(p, 2))])


# Dark Cacao (BS8-103): when played from trash, optional P: top HP card of each opp Cookie -> trash
def _cacao_trash(g, p, ck):
    if opp_cookies(g, p) and optional_pay(g, p, (P,), why="ping"):
        for t in list(opp_cookies(g, p)):
            g.hp_to_trash(t, 1)


register("BS8-103", on_play_from_trash=_cacao_trash)


# Rye Cookie (ST5-015): On Play, PP: 1 opp Cookie -> trash
def _rye(g, p, ck):
    if opp_cookies(g, p) and optional_pay(g, p, (P, P), why="remove"):
        t = g.choose(p, "remove_opp", opp_cookies(g, p), optional=False)
        remove_cookie(g, g.opp(p), t, "trash")


register("ST5-015", on_play=_rye)

# Red Bean (P-075): attack Then, if 15+ cards in trash, draw 1
register("P-075", attack_then=lambda g, p, a, t: len(p.trash) >= 15 and g.draw(p, 1))


# Moonlight (ST10-002): On Play, play PURPLE LV.2- Cookie from trash.
# Attack Then, cost: your PURPLE LV.2- Cookie -> trash: draw 2, discard 1.
def _moon_play(g, p, ck):
    play_from(g, p, _trash_cookies(p, lambda c: _purple(c) and c.level <= 2), "trash")


def _moon_then(g, p, attacker, target):
    opts = own_cookies(g, p, lambda c: _purple(c.card) and c.level <= 2, exclude=attacker)
    if opts:
        m = g.choose(p, "sacrifice_own", opts)
        if m is not None:
            remove_cookie(g, p, m, "trash")
            g.draw(p, 2)
            discard(g, p)


register("ST10-002", on_play=_moon_play, attack_then=_moon_then)


# Bittersweet Incense (BS3-114): view 5, play up to 1 PURPLE Cookie, rest to trash
def _incense(g, p):
    seen = g.view_top(p, 5)
    opts = [c for c in seen if c.is_cookie and _purple(c) and not c.has_special_play and not c.is_extra]
    pick = g.choose(p, "play_from_zone", opts) if len(p.battle) < 2 else None
    rest = list(seen)
    if pick is not None:
        rest.remove(pick)              # copies share one Card object: remove exactly one
    p.trash.extend(rest)
    g.end_view(p)
    if pick is not None:
        g.play_cookie(p, pick, "deck")


register("BS3-114", item=Item(tag="develop", can=lambda g, p: len(p.battle) < 2, run=_incense))

# Dragonfly Candy Brooch (ST5-018): opp Cookie with 4 or less HP -> trash
_hp4 = lambda c: c.remaining_hp <= 4
register("ST5-018", item=Item(
    tag="removal", can=lambda g, p: bool(opp_cookies(g, p, _hp4)),
    run=lambda g, p: remove_cookie(g, g.opp(p), g.choose(p, "remove_opp", opp_cookies(g, p, _hp4), optional=False), "trash")))


# Violet Dragonspout (ST5-017): random card from opp hand -> trash
def _dragonspout(g, p):
    o = g.opp(p)
    if o.hand:
        c = g.rng.choice(o.hand)
        o.hand.remove(c)
        o.trash.append(c)


register("ST5-017", item=Item(tag="disrupt", can=lambda g, p: bool(g.opp(p).hand), run=_dragonspout))


# Forbidden Grimoire (ST5-020) trap: P + your PURPLE LV.1 Cookie -> trash: opp Cookie -3 attack
def _grimoire(g, o, a, t):
    m = g.choose(o, "sacrifice_own", own_cookies(g, o, lambda c: _purple(c.card) and c.level == 1), optional=False)
    remove_cookie(g, o, m, "trash")
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -3)


register("ST5-020", trap=Trap(
    can=lambda g, o, a, t: bool(own_cookies(g, o, lambda c: _purple(c.card) and c.level == 1)),
    run=_grimoire))

# Hidden Warpgate (ST5-021) trap: opp Cookie with 2 or less HP -> trash
_hp2 = lambda c: c.remaining_hp <= 2
register("ST5-021", trap=Trap(
    can=lambda g, o, a, t: bool(opp_cookies(g, o, _hp2)),
    run=lambda g, o, a, t: remove_cookie(g, g.opp(o), g.choose(o, "remove_opp", opp_cookies(g, o, _hp2), optional=False), "trash")))


# Windswept Valley (ST5-022) stage: when an opp Cookie goes battle area -> trash by effect, rest: may draw 1
def _valley(g, sp, stage, ck):
    if ck.owner != sp.idx and not stage.rested and g.confirm(sp, "draw_optional"):
        stage.rested = True
        g.draw(sp, 1)


register("ST5-022", on_cookie_trashed=_valley)
