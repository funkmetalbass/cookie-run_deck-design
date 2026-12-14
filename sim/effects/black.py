"""Cards in my_decks/deck_black_dark-enchantress.txt."""
from .base import (Ability, Blocker, Item, SpecialPlay, Trap, FLIP_DISCARD_GAIN_HP, FLIP_DRAW_1,
                   discard, discard_matching, opp_cookies, optional_pay, own_cookies, ping, register,
                   remove_cookie)

K = "BLACK"
_black = lambda c: c.color == K


def _sp_in_battle(g, p):
    return any(c.card.has_special_play for c in p.battle)


def _lv5_or_sp_in_battle(g, p):
    return any(c.level >= 5 or c.card.has_special_play for c in p.battle)


def _keep_top_view(g, p, n, pred, purpose="view_pick"):
    """'View N cards from the top, reveal up to 1 <pred> card, add it to hand, rest to trash.'"""
    seen = g.view_top(p, n)
    pick = g.choose(p, purpose, [c for c in seen if pred(c)])
    rest = list(seen)
    if pick is not None:
        rest.remove(pick)              # copies share one Card object: remove exactly one
        p.hand.append(pick)
    p.trash.extend(rest)
    g.end_view(p)


# Special Play requirements (4-10)
_lv1_black = lambda c: _black(c.card) and c.level == 1
SP_ONE_LV1 = SpecialPlay(
    can=lambda g, p: bool(own_cookies(g, p, _lv1_black)),
    pay=lambda g, p: remove_cookie(g, p, g.choose(p, "sacrifice_own", own_cookies(g, p, _lv1_black),
                                                  optional=False), "trash"))
_lv2_black_sp = lambda c: _black(c.card) and c.level == 2 and c.card.has_special_play


def _pay_two_lv2(g, p):
    for _ in range(2):
        m = g.choose(p, "sacrifice_own", own_cookies(g, p, _lv2_black_sp), optional=False)
        remove_cookie(g, p, m, "trash")


SP_TWO_LV2 = SpecialPlay(can=lambda g, p: len(own_cookies(g, p, _lv2_black_sp)) >= 2, pay=_pay_two_lv2)

# Cream Skelecake Archer (BS11-098): Activate once/turn, K: if Special Play Cookie in battle, ping 1
register("BS11-098", activates=[Ability(
    "Cake Arrows", cost=(K,), once_per_turn=True, tag="damage",
    can=lambda g, p, src: _sp_in_battle(g, p) and bool(opp_cookies(g, p)),
    run=lambda g, p, src: ping(g, p, src, 1))])


# Skelecake Bomber (BS11-103): On Play, if hand 5-, return a Special Play Cookie from trash to hand
def _bomber(g, p, ck):
    if len(p.hand) <= 5:
        opts = [c for c in p.trash if c.is_cookie and c.has_special_play]
        c = g.choose(p, "trash_to_hand", opts)
        if c is not None:
            p.trash.remove(c)
            p.hand.append(c)


register("BS11-103", on_play=_bomber)


# Pomegranate (BS11-114): On Play, discard a BLACK card: if hand 5-, draw 2.
# Attack Then, discard 1: return Dark Enchantress Cookie from trash to hand.
def _pom_play(g, p, ck):
    if any(_black(c) for c in p.hand) and g.confirm(p, "pay_optional", why="draw", cost="discard Black card"):
        discard_matching(g, p, _black)
        if len(p.hand) <= 5:
            g.draw(p, 2)


def _pom_then(g, p, attacker, target):
    de = [c for c in p.trash if c.name == "Dark Enchantress Cookie"]
    if de and p.hand and g.confirm(p, "pay_optional", why="recover", cost="discard 1"):
        discard(g, p)
        p.trash.remove(de[0])
        p.hand.append(de[0])


register("BS11-114", on_play=_pom_play, attack_then=_pom_then)

# Jam Skelecake Grunt (BS11-094): Blocker, cost K
register("BS11-094", blocker=Blocker(cost=(K,)))


# Cake Witch (BS11-104): when it faints, view top 3, add up to 1 BLACK card to hand, rest to trash
register("BS11-104", on_faint=lambda g, p, ck: _keep_top_view(g, p, 3, _black))


# Cream Jelly Worm (BS11-097): Activate once/turn, K + discard 1: if Special Play Cookie in battle,
# opp LV.1 Cookie without 【Skill】 faints
_lv1_noskill = lambda c: c.level == 1 and not c.card.has_skill


def _worm(g, p, src):
    discard(g, p)
    t = g.choose(p, "remove_opp", opp_cookies(g, p, _lv1_noskill))
    if t is not None:
        g.faint(t)


register("BS11-097", activates=[Ability(
    "Stealthy Strike", cost=(K,), once_per_turn=True, tag="removal",
    can=lambda g, p, src: bool(p.hand) and _sp_in_battle(g, p) and bool(opp_cookies(g, p, _lv1_noskill)),
    run=_worm)])


# Licorice (BS11-092): Activate once/turn: this Cookie's LV becomes 1 this turn (enables Special Play)
def _licorice(g, p, src):
    src.level_override = 1


register("BS11-092", activates=[Ability(
    "Licorice Power", once_per_turn=True, tag="enable_sp",
    can=lambda g, p, src: src.level != 1, run=_licorice)])


# Mold Dough (BS11-111): Special Play; On Play, discard 1: ping 1
def _mold(g, p, ck):
    if p.hand and opp_cookies(g, p) and g.confirm(p, "pay_optional", why="ping", cost="discard 1"):
        discard(g, p)
        ping(g, p, ck, 1)


register("BS11-111", special_play=SP_ONE_LV1, on_play=_mold)


# Pom-pom Dough (BS11-112): Special Play; On Play, if hand 5-, return BLACK Cookie trash -> hand.
# Attack Then, discard 1: opponent can't use On Play of LV.2+ Cookies this turn.
def _pompom_play(g, p, ck):
    if len(p.hand) <= 5:
        c = g.choose(p, "trash_to_hand", [c for c in p.trash if c.is_cookie and _black(c)])
        if c is not None:
            p.trash.remove(c)
            p.hand.append(c)


def _pompom_then(g, p, attacker, target):
    if p.hand and g.confirm(p, "pompom_lock"):
        discard(g, p)
        g.set_turn_flag(p, "block_opp_on_play_lv2")


register("BS11-112", special_play=SP_ONE_LV1, on_play=_pompom_play, attack_then=_pompom_then)


# Venom Dough (BS11-113): Special Play; On Play, if hand 5-, draw 2. Attack Then, discard 1: +1 HP.
def _venom_then(g, p, attacker, target):
    if p.hand and g.confirm(p, "pay_optional", why="hp", cost="discard 1"):
        discard(g, p)
        g.gain_hp(attacker, 1)


register("BS11-113", special_play=SP_ONE_LV1, on_play=lambda g, p, ck: len(p.hand) <= 5 and g.draw(p, 2),
         attack_then=_venom_then)


# Dark Enchantress (BS11-115): Special Play (2 LV.2 Special Play Cookies); On Play, if opp support 4+,
# all opp Cookies take 1. Attack Then, optional KK: ping 2.
def _de_play(g, p, ck):
    if len(g.opp(p).support) >= 4:
        for t in list(opp_cookies(g, p)):
            g.deal_damage(t, 1, source=ck, kind="effect", source_player=p)


def _de_then(g, p, attacker, target):
    if opp_cookies(g, p) and optional_pay(g, p, (K, K), why="ping"):
        ping(g, p, attacker, 2)


register("BS11-115", special_play=SP_TWO_LV2, on_play=_de_play, attack_then=_de_then)

# Red Velvet Dragon (BS11-105): attack Then, if Special Play Cookie in battle, ping 1
register("BS11-105", attack_then=lambda g, p, a, t: _sp_in_battle(g, p) and ping(g, p, a, 1))

# FLIP Cookies
register("BS11-093", flip=FLIP_DISCARD_GAIN_HP)       # Poison Mushroom
register("BS11-095", flip=FLIP_DRAW_1)                # Matcha


# Draining Magic Circle (BS11-110) trap, K: opp Cookie -1 attack; another -1 if LV.5+ or Special Play Cookie
def _draining(g, o, a, t):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -2 if _lv5_or_sp_in_battle(g, o) else -1)


register("BS11-110", trap=Trap(run=_draining))


# Dark Enchantress's Castle (BS11-108) stage: Activate, rest: if you Special Played this turn, draw 1, discard 1
def _castle(g, p, src):
    g.draw(p, 1)
    discard(g, p)


register("BS11-108", activates=[Ability(
    "Castle", rest_self=True, tag="cycle",
    can=lambda g, p, src: bool(g.turn_flag(p, "special_played")), run=_castle)])


# World-reflecting Mirrors (BS11-106) trap, K (free with LV.5+ or Special Play Cookie): opp Cookie -1 attack
def _mirrors(g, o, a, t):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=a)
    if c is not None:
        g.add_mod(c, "atk_out", -1)


register("BS11-106", trap=Trap(run=_mirrors),
         cost_fn=lambda g, p: () if _lv5_or_sp_in_battle(g, p) else (K,))

# Emblem of Darkness (BS11-109), K: view 5, add a Special Play Cookie to hand, rest to trash
register("BS11-109", item=Item(tag="draw", run=lambda g, p: _keep_top_view(
    g, p, 5, lambda c: c.is_cookie and c.has_special_play)))
