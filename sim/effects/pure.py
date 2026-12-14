"""Pure (colorless) cards. Any deck can run them; their costs use {N} (any color)."""
from .base import Ability, Trap, opp_cookies, own_cookies, register

N = "MIX"

# White Lily Cookie (BS11-090, Ancient, LV.3, 6 HP, NNN 3). Its Activate plays [Avatar of Destiny] from the
# Extra Deck; the simulator has no Extra Deck support, so the Activate is never available and it plays as
# a plain 6-HP attacker.
register("BS11-090", notes="Activate needs the Extra Deck (not supported): plays as a plain attacker")


# Arena of Glory (BS7-108, Arena) trap, N: opp Cookie -1 attack this turn; then, if your break area is 3+ LV
# higher than the opponent's, an opp LV.3 Cookie gets another -2.
def _glory(g, o, attacker, target):
    c = g.choose(o, "debuff_attack", opp_cookies(g, o), attacker=attacker)
    if c is not None:
        g.add_mod(c, "atk_out", -1)
    if o.break_level >= g.opp(o).break_level + 3:
        lv3 = opp_cookies(g, o, lambda x: x.level == 3)
        t = g.choose(o, "debuff_attack", lv3, attacker=attacker)
        if t is not None:
            g.add_mod(t, "atk_out", -2)


register("BS7-108", trap=Trap(run=_glory))


# Cookies of Legend (BS4-111) stage, costs NNNNN to place. Activate, NNNNN + rest: every LV.2-or-lower Cookie
# in both battle areas goes to the bottom of its owner's deck; then one of your LV.3 Cookies gains +1 HP.
def _legend(g, p, src):
    for pl in g.players:
        for ck in [c for c in pl.battle if c.level <= 2]:
            g.leave_battle(ck, "deck_bottom")
    lv3 = own_cookies(g, p, lambda c: c.level == 3)
    if lv3:
        g.gain_hp(g.choose(p, "protect", lv3, optional=False), 1)


def _legend_good(g, p, src):
    """Only worth it when it removes more of the opponent's board than yours."""
    mine = sum(c.level for c in p.battle if c.level <= 2)
    theirs = sum(c.level for c in g.opp(p).battle if c.level <= 2)
    return theirs > 0 and theirs >= mine


register("BS4-111", activates=[Ability(
    "Cookies of Legend", cost=(N,) * 5, rest_self=True, tag="removal", can=_legend_good, run=_legend)])
