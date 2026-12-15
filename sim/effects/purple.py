"""Purple cards: those in my_decks/deck_purple_moonlight.txt plus tested candidates."""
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


# ------------------------------------------------------------------ candidates for rebuilding Purple Rye
from .base import VANILLA  # noqa: E402

for _id in ("BS6-088", "BS5-096", "BS2-070", "BS11-073", "BS2-052", "ST10-011"):
    register(_id, effects=VANILLA)   # Dr. Wasabi, Mint Choco, Kiwi, Marble Danish, Kumiho, Cream Unicorn


def _remove_lv_or_stage(g, p, max_lv):
    o = g.opp(p)
    opts = opp_cookies(g, p, lambda c: c.level <= max_lv) + ([o.stage] if o.stage else [])
    t = g.choose(p, "remove_opp", opts, optional=False)
    if t is o.stage:
        o.trash.append(o.stage.card)
        o.stage = None
    else:
        remove_cookie(g, o, t, "trash")


def _has_target(g, p, max_lv):
    return bool(opp_cookies(g, p, lambda c: c.level <= max_lv)) or bool(g.opp(p).stage)


# String Gummy Cookie (ST5-006): On Play, PP: opp LV.2- Cookie or opp Stage -> trash
register("ST5-006", on_play=lambda g, p, ck: _has_target(g, p, 2) and optional_pay(g, p, (P, P), why="remove")
         and _remove_lv_or_stage(g, p, 2))

# Madeleine Cookie (ST5-001): On Play, P: opp LV.1 Cookie or opp Stage -> trash
register("ST5-001", on_play=lambda g, p, ck: _has_target(g, p, 1) and optional_pay(g, p, (P,), why="remove")
         and _remove_lv_or_stage(g, p, 1))


# Clotted Cream Cookie (BS2-069): On Play, discard 1: opp LV.1 Cookie -> trash
def _clotted(g, p, ck):
    opts = opp_cookies(g, p, lambda c: c.level == 1)
    if opts and p.hand and g.confirm(p, "pay_optional", why="remove", cost="discard 1"):
        discard(g, p)
        t = g.choose(p, "remove_opp", opp_cookies(g, p, lambda c: c.level == 1))
        if t is not None:
            remove_cookie(g, g.opp(p), t, "trash")


register("BS2-069", on_play=_clotted)


# Pumpkin Pie Cookie (P-046): On Play, PP: top HP card of each opp Cookie -> trash
def _pumpkin_pie(g, p, ck):
    if opp_cookies(g, p) and optional_pay(g, p, (P, P), why="ping"):
        for t in list(opp_cookies(g, p)):
            g.hp_to_trash(t, 1)


register("P-046", on_play=_pumpkin_pie)


# Peppercorn Cookie (BS5-097): attack Then, if the target fainted, draw 2 and discard 2
def _peppercorn_then(g, p, attacker, target):
    if target not in g.opp(p).battle:
        g.draw(p, 2)
        discard(g, p, 2)


register("BS5-097", attack_then=_peppercorn_then)


# Dark Cacao Cookie (BS3-100, Ancient): On Play, PP: up to 2 opp Cookies lose top HP card.
# Attack Then: 1 opp Cookie loses top HP card.
def _cacao3_play(g, p, ck):
    if opp_cookies(g, p) and optional_pay(g, p, (P, P), why="ping"):
        for t in list(opp_cookies(g, p))[:2]:
            g.hp_to_trash(t, 1)


def _cacao3_then(g, p, attacker, target):
    t = g.choose(p, "damage", opp_cookies(g, p), amount=1)
    if t is not None:
        g.hp_to_trash(t, 1)


register("BS3-100", on_play=_cacao3_play, attack_then=_cacao3_then)

# Little Star (ST10-013), P + your PURPLE LV.1 Cookie -> trash: opp LV.2- Cookie -> trash
_lv1p = lambda c: c.card.color == P and c.level == 1


def _little_star(g, p):
    m = g.choose(p, "sacrifice_own", own_cookies(g, p, _lv1p), optional=False)
    remove_cookie(g, p, m, "trash")
    t = g.choose(p, "remove_opp", opp_cookies(g, p, lambda c: c.level <= 2))
    if t is not None:
        remove_cookie(g, g.opp(p), t, "trash")


register("ST10-013", item=Item(tag="removal", run=_little_star,
                               can=lambda g, p: bool(own_cookies(g, p, _lv1p))
                               and bool(opp_cookies(g, p, lambda c: c.level <= 2))))


# Lunar Compendium (ST10-014), P + your PURPLE LV.1 Cookie -> trash: ping 1
def _lunar(g, p):
    m = g.choose(p, "sacrifice_own", own_cookies(g, p, _lv1p), optional=False)
    remove_cookie(g, p, m, "trash")
    ping(g, p, None, 1)


register("ST10-014", item=Item(tag="damage", run=_lunar,
                               can=lambda g, p: bool(own_cookies(g, p, _lv1p)) and bool(opp_cookies(g, p))))


# Silver Fork Judgment (BS10-114) trap, PPP: opp Cookie -3 attack, then mill opponent 3
def _fork(g, o, a, t):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -3)
    g.mill(g.opp(o), 3)


register("BS10-114", trap=Trap(run=_fork))

from .base import Blocker  # noqa: E402
register("BS8-116", "BS2-067", "ST10-004", blocker=Blocker(cost=(P,)))   # Milk, Angel, Wizard (Blockers)
register("BS13-078", effects=VANILLA)                                  # Hydrangea Cookie (L3, 6 HP, NNN 3)


# Shining Glitter Cookie (BS4-095): On Play, P: opp Stage -> trash
def _glitter4(g, p, ck):
    o = g.opp(p)
    if o.stage and optional_pay(g, p, (P,), why="remove"):
        o.trash.append(o.stage.card)
        o.stage = None


register("BS4-095", on_play=_glitter4)

register("P-049", "BS3-108", "BS2-076", effects=VANILLA)        # Herb (NN 2), Milk (PN 2), Hero (L3, NNN 4)
# Young Milk Villager Cookie (BS8-115): On Play, if 5 or fewer cards in your trash, +1 HP
register("BS8-115", on_play=lambda g, p, ck: len(p.trash) <= 5 and g.gain_hp(ck, 1))


# ------------------------------------------------------------------ trash-count (15+) package
def _t15(p):
    return len(p.trash) >= 15


register("BS11-072", activates=[Ability(                                     # Dark Choco Cookie (L2)
    "Dark Choco", cost=(P,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: _t15(p) and bool(opp_cookies(g, p)), run=lambda g, p, src: ping(g, p, src, 1))])
register("BS2-073", atk_bonus=lambda g, p, ck: 2 if _t15(p) else 0)          # Peperoncino Cookie
register("BS9-112", atk_bonus=lambda g, p, ck: 1 if _t15(p) else 0)          # Pumpkin Pie Cookie (L1)
register("BS5-103", atk_bonus=lambda g, p, ck: len(p.trash) // 15)           # Scorpion Cookie
register("BS5-102", on_play=lambda g, p, ck: g.mill(p, 3))                   # Purple Yam Cookie (mill is "up to"; AI always mills)
register("BS5-089", attack_then=lambda g, p, a, t: g.mill(p, 3))             # Muscle Cookie


def _stardust_play(g, p, ck):
    if _t15(p):
        for t in list(opp_cookies(g, p)):
            g.deal_damage(t, 1, source=ck, kind="effect", source_player=p)


def _stardust_then(g, p, attacker, target):
    opts = own_cookies(g, p, lambda c: c.card.color == P and c.level == 1)
    if opts and target in g.opp(p).battle and g.confirm(p, "pay_optional", why="ping", cost="LV1 to trash"):
        remove_cookie(g, p, g.choose(p, "sacrifice_own", opts, optional=False), "trash")
        g.deal_damage(target, 1, source=attacker, kind="effect", source_player=p)


register("ST10-008", on_play=_stardust_play, attack_then=_stardust_then)    # Stardust Cookie
register("ST10-016", item=Item(tag="damage", can=lambda g, p: _t15(p) and bool(opp_cookies(g, p)),
                               run=lambda g, p: ping(g, p, None, 1)))      # Delicate Glass Flower


def _concoction(g, p):
    before = len(p.trash)
    g.mill(p, 3)
    milled = p.trash[before:]
    if any(c.type == "ITEM" and c.color == P for c in milled) and p.battle:
        g.gain_hp(g.choose(p, "protect", p.battle, optional=False), 1)


register("BS8-121", item=Item(tag="utility", run=_concoction))              # Black Concoction
register("BS8-113", activates=[Ability(                                     # Knight Cookie
    "Knight", once_per_turn=True, tag="untap",
    can=lambda g, p, src: _t15(p) and src.rested, run=lambda g, p, src: setattr(src, "rested", False))])


# ------------------------------------------------------------------ candidates for rebuilding Purple
from .base import VANILLA  # noqa: E402

for _id in ("BS2-053", "BS10-101", "BS4-097", "BS7-099", "BS3-110", "BS9-109"):
    register(_id, effects=VANILLA)  # Ninja (L1 4HP), Onion (L2 5HP), Cream Puff (L2 5HP), Werewolf, Purple Yam (L3), Candy Corn
register("BS10-109", effects=VANILLA, notes="'placed into trash -> mill 3' trigger not implemented")  # Licorice (L2 5HP)


def _remove_opp_if(g, p, pred, cost):
    if opp_cookies(g, p, pred) and optional_pay(g, p, cost, purpose="pay_optional"):
        t = g.choose(p, "remove_opp", opp_cookies(g, p, pred), optional=False)
        remove_cookie(g, g.opp(p), t, "trash")


# Carol (ST5-010): On Play, P: opp Cookie with 2 or less HP -> trash
register("ST5-010", on_play=lambda g, p, ck: _remove_opp_if(g, p, lambda c: c.remaining_hp <= 2, (P,)))


# Wind Archer (BS2-058): On Play, P: opp LV.3 Cookie -> trash. Attack Then: if 15+ in trash, ping 1
register("BS2-058", on_play=lambda g, p, ck: _remove_opp_if(g, p, lambda c: c.level == 3, (P,)),
         attack_then=lambda g, p, a, t: len(p.trash) >= 15 and ping(g, p, a, 1))

# Purple Yam (BS2-065, L3 PPPP 4): On Play, P: opponent's stage -> trash
def _yam_stage(g, p, ck):
    o = g.opp(p)
    if o.stage and optional_pay(g, p, (P,)):
        o.trash.append(o.stage.card)
        o.stage = None


register("BS2-065", on_play=_yam_stage)


# Poison Mushroom (BS2-055, L3): On Play, P: all LV.2- Cookies in both battle areas -> trash
def _mushroom(g, p, ck):
    o = g.opp(p)
    theirs = opp_cookies(g, p, lambda c: c.level <= 2)
    mine = own_cookies(g, p, lambda c: c.level <= 2, exclude=ck)
    if not theirs:
        return
    # play it only when it removes more of theirs than ours (weighted by remaining HP)
    if sum(c.remaining_hp + c.level for c in theirs) <= sum(c.remaining_hp + c.level for c in mine):
        return
    if optional_pay(g, p, (P,)):
        for c in theirs:
            remove_cookie(g, o, c, "trash")
        for c in own_cookies(g, p, lambda c: c.level <= 2, exclude=ck):
            remove_cookie(g, p, c, "trash")


register("BS2-055", on_play=_mushroom)


# Moonlight (BS4-089, L3 6HP): On Play, mill opp 5; if opp has 2 Cookies, one of them -> trash.
# Attack Then: if opp trash 15+, draw 2 and discard 1
def _moon4_play(g, p, ck):
    o = g.opp(p)
    g.mill(o, 5)
    if len(o.battle) == 2:
        t = g.choose(p, "remove_opp", opp_cookies(g, p))
        if t is not None:
            remove_cookie(g, o, t, "trash")


def _moon4_then(g, p, a, t):
    if len(g.opp(p).trash) >= 15:
        g.draw(p, 2)
        discard(g, p)


register("BS4-089", on_play=_moon4_play, attack_then=_moon4_then)


# Cream Unicorn (BS2-068, L2 5HP): On Play, discard 1: return a PURPLE card from trash to hand
def _unicorn(g, p, ck):
    opts = [c for c in p.trash if _purple(c)]
    if p.hand and opts and optional_pay(g, p, ()):
        discard(g, p)
        pick = g.choose(p, "return_to_hand", [c for c in p.trash if _purple(c)])
        if pick is not None:
            p.trash.remove(pick)
            p.hand.append(pick)


register("BS2-068", on_play=_unicorn)

# Witchberry (P-055, L2): On Play, if opp trash 15+, opp LV.1 Cookie takes 2
register("P-055", on_play=lambda g, p, ck: len(g.opp(p).trash) >= 15
         and ping(g, p, ck, 2, pred=lambda c: c.level == 1))


# Traps
def _debuff(g, o, a, n, pred=None):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o, pred), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -n)
    return c


def _altar(g, o, a, t):
    _debuff(g, o, a, 3)
    if len(o.trash) >= 15:
        x = g.choose(o, "remove_opp", opp_cookies(g, o, lambda c: c.remaining_hp <= 2))
        if x is not None:
            remove_cookie(g, g.opp(o), x, "trash")


register("BS3-117", trap=Trap(run=_altar))                                                  # Chocolate Altar of the Fallen
register("BS2-080", trap=Trap(can=lambda g, o, a, t: len(o.trash) >= 15,
                              run=lambda g, o, a, t: _debuff(g, o, a, 3)))                  # Abandoned Cloud Nest
register("ST10-017", trap=Trap(run=lambda g, o, a, t: (_debuff(g, o, a, 2), g.mill(o, 3))))  # Inside the Clock Tower
register("ST10-019", trap=Trap(run=lambda g, o, a, t: _debuff(g, o, a, 2 if len(o.trash) >= 20 else 1)))  # Sleeping Moon


def _reunion(g, o, a, t):
    _debuff(g, o, a, 2)
    opts = [c for c in o.trash if c.is_cookie and _purple(c) and c.level == 3]
    pick = g.choose(o, "return_to_hand", opts) if opts else None
    if pick is not None:
        o.trash.remove(pick)
        o.hand.append(pick)


register("ST10-018", trap=Trap(run=_reunion))                                               # Reunion of Star and Moon


# Items
def _shards(g, p):
    ping(g, p, None, 2)
    g.mill(p, 3)


register("BS4-107", item=Item(tag="damage", run=_shards,
                              can=lambda g, p: len(g.opp(p).trash) >= 15 and bool(opp_cookies(g, p))))  # Moonlight Shards


def _incantation(g, p):
    m = g.choose(p, "sacrifice_own", own_cookies(g, p, lambda c: _purple(c.card) and c.level == 1), optional=False)
    remove_cookie(g, p, m, "trash")
    ping(g, p, None, 2)


register("BS2-077", item=Item(tag="damage", run=_incantation,
                              can=lambda g, p: bool(own_cookies(g, p, lambda c: _purple(c.card) and c.level == 1))
                              and bool(opp_cookies(g, p))))                                 # Forbidden Incantation
