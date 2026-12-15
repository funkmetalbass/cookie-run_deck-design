"""Cards in my_decks/deck_red_blossom.txt."""
from .base import (VANILLA, Ability, CardEffects, Item, Trap, FLIP_DISCARD_GAIN_HP, FLIP_DRAW_1,
                   buff_attack, opp_cookies, optional_pay, own_cookies, ping, register)

R, N = "RED", "MIX"


def _arena_dealt(g, p):
    return bool(g.turn_flag(p, "arena_effect_damage"))


# Blossom Cookie (P-103)
def _blossom_play(g, p, ck):
    if opp_cookies(g, p) and optional_pay(g, p, (R,), why="ping"):
        ping(g, p, ck, 1)


def _blossom_then(g, p, attacker, target):
    t = g.choose(p, "cost_reduce", own_cookies(g, p, lambda c: c.card.has_kw("arena"), exclude=attacker))
    if t is not None:
        g.add_mod(t, "cost_reduce", R)


register("P-103", on_play=_blossom_play, attack_then=_blossom_then,
         notes="Arena keyword added via card_corrections.json (confirmed on the physical card).")

# Espresso Cookie (ST1-009): +1 attack damage while your break area is LV.6+
register("ST1-009", atk_bonus=lambda g, p, ck: 1 if p.break_level >= 6 else 0)

# FLIP Cookies
register("ST1-015", "ST1-001", "ST1-004", flip=FLIP_DISCARD_GAIN_HP)   # Pistachio, Princess, Carrot
register("ST1-013", flip=FLIP_DRAW_1)                                  # Adventurer

# Vanilla
register("ST1-014", effects=VANILLA)   # Peperoncino
register("ST1-006", effects=VANILLA)   # GingerBright

# Cherry Blossom Cookie (ST1-008): Activate, once/turn, RR + rest: up to 2 opp Cookies take 1 each
register("ST1-008", activates=[Ability(
    "Cherry Blossom", cost=(R, R), once_per_turn=True, rest_self=True, tag="damage",
    can=lambda g, p, src: bool(opp_cookies(g, p)),
    run=lambda g, p, src: ping(g, p, src, 1, count=2))])

# Strawberry Crepe Cookie (P-051): Activate, once/turn, R: if break LV.2+, opp LV.1 Cookie takes 2
register("P-051", activates=[Ability(
    "Magichanical Engineering", cost=(R,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: p.break_level >= 2 and bool(opp_cookies(g, p, lambda c: c.level == 1)),
    run=lambda g, p, src: ping(g, p, src, 2, pred=lambda c: c.level == 1))])


# Mint Choco Cookie (ST1-007): On Play, R: another of your Cookies +1 attack this turn
def _mint_play(g, p, ck):
    if own_cookies(g, p, exclude=ck) and optional_pay(g, p, (R,), why="buff"):
        buff_attack(g, p, 1, exclude=ck)


register("ST1-007", on_play=_mint_play)


# Ninja Cookie (ST1-002): On Play, R: if break LV.6+, ping 1
def _ninja_play(g, p, ck):
    if p.break_level >= 6 and opp_cookies(g, p) and optional_pay(g, p, (R,), why="ping"):
        ping(g, p, ck, 1)


register("ST1-002", on_play=_ninja_play)

# Items
register("ST1-019", item=Item(tag="buff", can=lambda g, p: bool(p.battle),
                              run=lambda g, p: buff_attack(g, p, 1)))           # Fiery Jelly Clump
_knife_ok = lambda c: c.remaining_hp == 1 and c.level >= 2
register("ST1-017", item=Item(tag="buff", can=lambda g, p: bool(own_cookies(g, p, _knife_ok)),
                              run=lambda g, p: buff_attack(g, p, 2, pred=_knife_ok)))  # Exceptional Cake Knife
register("ST1-016", item=Item(tag="damage", can=lambda g, p: bool(opp_cookies(g, p)),
                              run=lambda g, p: ping(g, p, None, 1)))            # Icky Sticky Jelly


def _snail(g, p):
    t = g.choose(p, "protect", own_cookies(g, p, lambda c: c.remaining_hp == 1))
    if t is not None:
        g.add_mod(t, "dmg_in", -2, until_turn=g.turn + 1)


register("ST1-018", item=Item(tag="defense", run=_snail,
                              can=lambda g, p: bool(own_cookies(g, p, lambda c: c.remaining_hp == 1))))


# Traps
def _debuff(g, o, amount, attacker):
    t = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=attacker)
    if t is not None:
        g.add_mod(t, "atk_out", -amount)
    return t


register("ST1-020", trap=Trap(run=lambda g, o, a, t: _debuff(g, o, 2, a)))      # Overhydrated Dough Swamp
register("ST1-021", trap=Trap(                                                   # Ouch-Inducing Star Jelly
    can=lambda g, o, a, t: bool(opp_cookies(g, o, lambda c: c.remaining_hp == 1)),
    run=lambda g, o, a, t: ping(g, o, None, 1, pred=lambda c: c.remaining_hp == 1)))


def _golem(g, o, attacker, target):
    t = _debuff(g, o, 2, attacker)
    if t is not None and optional_pay(g, o, (R, R), why="ping"):
        g.deal_damage(t, 1, source=None, kind="effect", source_player=o)


register("BS7-021", trap=Trap(                                                   # Labyrinth Golem Attack
    can=lambda g, o, a, t: bool(own_cookies(g, o, lambda c: c.card.has_kw("arena"))),
    run=_golem))

# Scovillia Quarters (BS7-022) stage: Activate, R + rest: if Arena effect damage this turn, ping 1
register("BS7-022", activates=[Ability(
    "Scovillia Quarters", cost=(R,), rest_self=True, tag="damage",
    can=lambda g, p, src: _arena_dealt(g, p) and bool(opp_cookies(g, p)),
    run=lambda g, p, src: ping(g, p, None, 1))])

# Chili Pepper Cookie (BS7-013): your RED Arena LV.2+ Cookies deal +1 effect damage
register("BS7-013", effect_dmg_bonus=lambda g, p, src, holder:
         1 if src.card.color == "RED" and src.card.has_kw("arena") and src.level >= 2 else 0)

# Cream Unicorn Cookie (BS7-016): On Play, if Arena effect damage this turn, draw 1
register("BS7-016", on_play=lambda g, p, ck: _arena_dealt(g, p) and g.draw(p, 1))

# Mala Sauce Cookie (BS7-004): Activate, once/turn, R: if Arena effect damage this turn, ping 1
register("BS7-004", activates=[Ability(
    "Even Spicier!", cost=(R,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: _arena_dealt(g, p) and bool(opp_cookies(g, p)),
    run=lambda g, p, src: ping(g, p, src, 1))])


# Crushed Pepper Cookie (BS4-013): Activate once/turn R: ping 1. Attack Then, optional R: 1 more damage.
def _crushed_then(g, p, attacker, target):
    if target in g.opp(p).battle and optional_pay(g, p, (R,), why="ping"):
        g.deal_damage(target, 1, source=attacker, kind="effect", source_player=p)


register("BS4-013", attack_then=_crushed_then, activates=[Ability(
    "Burning Passion", cost=(R,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: bool(opp_cookies(g, p)),
    run=lambda g, p, src: ping(g, p, src, 1))])


# ------------------------------------------------------------------ added with the 4x Blossom update
# Pastel Meringue Cookie (BS12-006, Arena): Activate once/turn, R + "set 1 Arena Cookie in your battle
# area as active" (cost, read literally: needs a rested Arena Cookie): ping 1. See RULES_NOTES 19.
def _rested_arena(g, p):
    return [c for c in p.battle if c.rested and c.card.has_kw("arena")]


def _pastel(g, p, src):
    t = g.choose(p, "set_active", _rested_arena(g, p), optional=False)
    t.rested = False
    ping(g, p, src, 1)


register("BS12-006", activates=[Ability(
    "Quality Stitching", cost=(R,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: bool(_rested_arena(g, p)) and bool(opp_cookies(g, p)), run=_pastel)])


def _other_arena(g, p, attacker):
    return bool(own_cookies(g, p, lambda c: c.card.has_kw("arena"), exclude=attacker))


# Crushed Pepper Cookie (BS7-015, Arena): attack 1; Then, if another Arena Cookie, deals 2 damage
# (to the attacked Cookie, as effect damage from this Cookie)
def _crushed7_then(g, p, attacker, target):
    if _other_arena(g, p, attacker) and target in g.opp(p).battle:
        g.deal_damage(target, 2, source=attacker, kind="effect", source_player=p)


register("BS7-015", attack_then=_crushed7_then)

# Jalapeño Cookie (BS7-018, Arena): attack 4; Then, if another Arena Cookie, ping 1
register("BS7-018", attack_then=lambda g, p, a, t: _other_arena(g, p, a) and ping(g, p, a, 1))


# ------------------------------------------------------------------ candidates for improving Red vs Blue
from .base import discard, remove_cookie  # noqa: E402,F401

for _id in ("BS1-021", "BS5-002", "BS8-014", "ST6-003", "BS7-005", "BS9-004", "BS3-015", "BS13-002",
            "BS4-017", "BS8-007", "BS1-007", "BS6-005"):
    register(_id, effects=VANILLA)  # Whipped Cream, Strawberry, Pomegranate, Devil, Marble Danish, Linzer,
    # Capsaicin (L2 5HP), Barley Sentry (L3 6HP), Hot Scovillia Student, Dark Choco (L3), Melon Bun, Buttercream Choco


def _hollyberry_then(g, p, a, t):
    others = own_cookies(g, p, exclude=a)
    if others:
        g.add_mod(g.choose(p, "buff_attack", others, optional=False), "atk_out", 1)


register("BS3-017", damage_cap=2, attack_then=_hollyberry_then)               # Hollyberry (L3): damage 3+ -> 2

# Rebel (BS2-003): On Play, RR: opp Cookie takes 2
register("BS2-003", on_play=lambda g, p, ck: opp_cookies(g, p) and optional_pay(g, p, (R, R)) and ping(g, p, ck, 2))

# Dark Choco (BS1-003): Activate once/turn, R + discard 1: ping 1
register("BS1-003", activates=[Ability(
    "Dark Choco", cost=(R,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: bool(p.hand) and bool(opp_cookies(g, p)),
    run=lambda g, p, src: (discard(g, p), ping(g, p, src, 1)))])

# Xitang (BS13-019): Activate once/turn: opp Cookie with 4+ HP takes 1 (attack draw text not implemented)
register("BS13-019", activates=[Ability(
    "Xitang", once_per_turn=True, tag="damage",
    can=lambda g, p, src: bool(opp_cookies(g, p, lambda c: c.remaining_hp >= 4)),
    run=lambda g, p, src: ping(g, p, src, 1, pred=lambda c: c.remaining_hp >= 4))],
    notes="attack 'Then' draw not implemented")


# Xiaolongbao (BS13-014): when it faints, draw 1 and an opp Cookie with 3+ HP takes 2
def _xlb_faint(g, p, ck):
    g.draw(p, 1)
    ping(g, p, None, 2, pred=lambda c: c.remaining_hp >= 3)


register("BS13-014", on_faint=_xlb_faint, notes="attack 'Then' hand discard not implemented")

# Madeleine (BS4-003): attack Then, if another RED Cookie in your battle area, ping 1
register("BS4-003", attack_then=lambda g, p, a, t: any(c is not a and c.card.color == R for c in p.battle)
         and ping(g, p, a, 1))


# Traps
def _rb_debuff(g, o, a, n):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -n)
    return c


def _oath(g, o, a, t):
    _rb_debuff(g, o, a, 3)
    mine = own_cookies(g, o)
    if mine:
        g.deal_damage(g.choose(o, "self_damage", mine, optional=False), 1, kind="effect")


def _shattered(g, o, a, t):
    _rb_debuff(g, o, a, 3)
    if o.hand and opp_cookies(g, o):
        discard(g, o)
        ping(g, o, None, 1)


register("BS3-021", trap=Trap(run=_oath))                                                     # Oath on the Shield
register("BS10-015", trap=Trap(run=_shattered))                                               # Shattered Shield
register("BS13-010", trap=Trap(run=lambda g, o, a, t: (_rb_debuff(g, o, a, 2),
                                                       ping(g, o, None, 1, pred=lambda c: c.remaining_hp >= 4))))  # Eternal Vow
register("ST6-017", trap=Trap(run=lambda g, o, a, t: (lambda c: c is not None and any(x.remaining_hp == 1 for x in o.battle)
                                                      and g.add_mod(c, "atk_out", -1))(_rb_debuff(g, o, a, 2))))  # Restored Power of Fire


# Items
def _cherry_bomb(g, p):
    discard(g, p)
    ping(g, p, None, 3)


register("BS1-022", item=Item(tag="damage", run=_cherry_bomb,
                              can=lambda g, p: len(p.hand) >= 2 and bool(opp_cookies(g, p))))  # Giant Cherry Bomb


def _dancheong(g, p):
    discard(g, p)
    c = g.choose(p, "damage", opp_cookies(g, p, lambda c: c.remaining_hp >= 3), optional=False)
    g.deal_damage(c, 3 if c.level == 1 else 2, kind="effect", source_player=p)


register("BS13-017", item=Item(tag="damage", run=_dancheong,
                               can=lambda g, p: len(p.hand) >= 2 and bool(opp_cookies(g, p, lambda c: c.remaining_hp >= 3))))  # Blooming Dancheong


def _dragons_breath(g, p):
    discard(g, p)
    ts = opp_cookies(g, p)
    first = g.choose(p, "damage", ts, optional=False)
    g.deal_damage(first, 2, kind="effect", source_player=p)
    rest = [c for c in opp_cookies(g, p) if c is not first]
    if rest:
        g.deal_damage(rest[0], 1, kind="effect", source_player=p)


register("ST6-016", item=Item(tag="damage", run=_dragons_breath,
                              can=lambda g, p: len(p.hand) >= 2 and bool(opp_cookies(g, p))))  # Dragon's Breath (red)
