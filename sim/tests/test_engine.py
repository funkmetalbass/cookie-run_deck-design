"""Rule and card tests. Run with:  python -m pytest sim/tests -q"""
import pytest

from sim.agents import HeuristicAgent, RandomAgent
from sim.cards import get_card, load_deck, validate_deck
from sim.engine import CookieInPlay, Game, GameOver, SupportCard, UnimplementedCard

RED_DECK = "my_decks/deck_red_blossom.txt"
GREEN_DECK = "my_decks/deck_green_blossom.txt"
C = get_card
FILLER = C("ST1-014")      # Peperoncino, vanilla LV.3 RED


class Scripted(HeuristicAgent):
    """Heuristic agent whose yes/no answers can be forced per purpose."""
    def __init__(self, answers=None):
        self.answers = answers or {}

    def confirm(self, g, p, purpose, ctx):
        return self.answers.get(purpose, True)


def blank_game(deck_cards=None, agents=None):
    deck = deck_cards or [FILLER] * 60
    g = Game(list(deck), list(deck), *(agents or (Scripted(), Scripted())), seed=1, first=0)
    g.in_setup = False
    g.turn = 2
    g.turn_player = 0
    for p in g.players:
        p.hand = []
    return g


def put(g, pidx, card_id, hp=None, deck_card=FILLER):
    p = g.players[pidx]
    card = C(card_id)
    ck = CookieInPlay(card=card, owner=pidx)
    ck.hp = [deck_card] * (card.hp if hp is None else hp)
    p.battle.append(ck)
    return ck


def support(g, pidx, *colors_or_ids):
    for x in colors_or_ids:
        g.players[pidx].support.append(SupportCard(C(x)))


# --------------------------------------------------------------- data / loader
def test_alt_art_ids_resolve():
    assert C("BS8-103").name == "Dark Cacao Cookie"
    assert C("BS8-103").type == "COOKIE" and C("BS8-104").is_extra


def test_attack_parsing():
    assert C("ST1-009").attack_cost == ("RED",) * 3 and C("ST1-009").attack_damage == 3
    assert C("BS7-004").attack_cost == ("RED", "RED", "MIX") and C("BS7-004").attack_damage == 3
    assert C("BS7-013").attack_damage == 1            # "Hand it over! NOW! 1"
    assert C("BS7-021").play_cost == ("RED", "MIX")


def test_my_decks_are_legal():
    for path in (RED_DECK, GREEN_DECK):
        assert validate_deck(load_deck(path)) == []


def test_unimplemented_cards_are_refused():
    with pytest.raises(UnimplementedCard):
        Game(load_deck("my_decks/deck_blue_bubbles.txt"), load_deck(RED_DECK),
             HeuristicAgent(), HeuristicAgent())


# --------------------------------------------------------------- costs
def test_mix_cost_and_color_matching():
    g = blank_game()
    p = g.players[0]
    support(g, 0, "ST3-013")             # one GREEN card
    assert not g.can_pay(p, ("RED",))
    assert g.can_pay(p, ("MIX",))
    support(g, 0, "ST1-014")             # one RED card
    assert g.pay(p, ("RED", "MIX"))
    assert all(s.rested for s in p.support)
    assert not g.can_pay(p, ("MIX",))   # rested cards can't pay


def test_pure_support_pays_only_mix():
    g = blank_game()
    support(g, 0, "BS7-108")             # Arena of Glory, PURE
    assert not g.can_pay(g.players[0], ("RED",))
    assert g.can_pay(g.players[0], ("MIX",))


# --------------------------------------------------------------- damage / faint / win
def test_damage_faint_goes_to_break_and_hp_to_trash():
    g = blank_game()
    a = put(g, 0, "ST1-014")
    t = put(g, 1, "ST1-002", hp=2)       # Ninja LV.2
    g.deal_damage(t, 5, source=a, kind="attack")
    o = g.players[1]
    assert t not in o.battle and o.break_level == 2 and len(o.trash) == 2


def test_flip_plus_hp_saves_cookie_on_last_hp_card():
    g = blank_game()
    t = put(g, 1, "ST1-014", hp=0)
    t.hp = [C("ST1-015")]                # Pistachio FLIP on the only HP card
    g.players[1].hand = [FILLER]         # something to discard
    g.deal_damage(t, 1, kind="attack")
    assert t in g.players[1].battle and t.remaining_hp == 1


def test_flip_can_be_declined():
    g = blank_game(agents=(Scripted(), Scripted({"flip": False})))
    put(g, 0, "ST1-014")
    t = put(g, 1, "ST1-014", hp=0)
    t.hp = [C("ST1-015")]
    g.players[1].hand = [FILLER]
    g.deal_damage(t, 1, kind="attack")
    assert t not in g.players[1].battle


def test_break_area_ten_loses():
    g = blank_game()
    g.players[1].break_area = [FILLER] * 3       # LV 9
    t = put(g, 1, "ST1-002", hp=1)               # LV 2
    put(g, 1, "ST1-014")
    with pytest.raises(GameOver) as e:
        g.deal_damage(t, 1, kind="attack")
    assert e.value.winner == 0


def test_no_cookies_anywhere_loses():
    g = blank_game()
    put(g, 0, "ST1-014")
    t = put(g, 1, "ST1-013", hp=1)
    g.deal_damage(t, 1)
    with pytest.raises(GameOver) as e:
        g.process_replacements()
    assert e.value.winner == 0


def test_refresh_moves_cookie_to_break_and_reshuffles():
    g = blank_game()
    put(g, 0, "ST1-014")
    put(g, 1, "ST1-014")
    p = g.players[0]
    p.deck = []
    p.trash = [C("ST1-013"), C("ST1-019"), C("ST1-002")]
    g.draw(p, 1)
    assert p.break_level == 1                   # lowest-level Cookie chosen
    assert len(p.deck) + len(p.hand) == 2


def test_refresh_without_cookie_loses():
    g = blank_game()
    p = g.players[0]
    p.deck, p.trash = [], [C("ST1-019")]
    with pytest.raises(GameOver) as e:
        g.draw(p, 1)
    assert e.value.winner == 1


# --------------------------------------------------------------- turn structure
def test_first_player_cannot_attack_turn_one():
    g = blank_game()
    g.turn = 1
    put(g, 0, "ST1-014")
    put(g, 1, "ST1-014")
    support(g, 0, "ST1-014", "ST1-014", "ST1-014")
    assert not [a for a in g.legal_actions(g.players[0]) if a.kind == "attack"]
    g.turn = 3
    assert [a for a in g.legal_actions(g.players[0]) if a.kind == "attack"]


def test_battle_area_holds_two():
    g = blank_game()
    put(g, 0, "ST1-014")
    put(g, 0, "ST1-014")
    g.players[0].hand = [C("ST1-002")]
    assert not [a for a in g.legal_actions(g.players[0]) if a.kind == "play"]


def test_setup_and_full_game_runs():
    r = Game(load_deck(RED_DECK), load_deck(GREEN_DECK), HeuristicAgent(), HeuristicAgent(), seed=3).run()
    assert r.reason


@pytest.mark.parametrize("seed", range(400))
def test_random_play_never_crashes(seed):
    g = Game(load_deck(RED_DECK), load_deck(GREEN_DECK), RandomAgent(seed), RandomAgent(seed + 1), seed=seed)
    r = g.run()
    assert isinstance(r, GameOver)
    for p in g.players:          # card conservation: 60 cards somewhere
        n = len(p.deck) + len(p.hand) + len(p.trash) + len(p.break_area) + len(p.support) \
            + sum(1 + len(c.hp) + len(c.equips) for c in p.battle) + (1 if p.stage else 0)
        assert n == 60


# --------------------------------------------------------------- battle and cards
def test_espresso_bonus_at_break_six():
    g = blank_game()
    a = put(g, 0, "ST1-009")
    t = put(g, 1, "ST1-014")
    assert g.attack_damage(a, t) == 3
    g.players[0].break_area = [FILLER, FILLER]       # LV 6
    assert g.attack_damage(a, t) == 4


def test_trap_reduces_attack():
    g = blank_game()
    a = put(g, 0, "ST1-014")                         # 3 dmg, cost NNN
    t = put(g, 1, "ST1-014", hp=6)
    support(g, 0, "ST1-014", "ST1-014", "ST1-014")
    support(g, 1, "ST1-014")
    g.players[1].hand = [C("ST1-020")]               # Overhydrated: -2
    g.battle(g.players[0], a, t)
    assert t.remaining_hp == 6 - 1


def test_divine_light_crystal_keeps_one_hp():
    g = blank_game()
    a = put(g, 0, "ST1-014")
    t = put(g, 1, "ST3-013", hp=2)
    support(g, 0, "ST1-014", "ST1-014", "ST1-014")
    support(g, 1, "ST3-013", "ST3-013")
    g.players[1].hand = [C("ST3-020")]
    g.battle(g.players[0], a, t)
    assert t in g.players[1].battle and t.remaining_hp == 1
    assert not g.mods                                 # battle-only effect removed


def test_chili_pepper_adds_effect_damage_for_red_arena_lv2():
    g = blank_game()
    put(g, 0, "BS7-013")                              # Chili Pepper
    mala = put(g, 0, "BS7-004")                       # Mala Sauce, RED Arena LV.2
    t = put(g, 1, "ST1-014", hp=6)
    g.deal_damage(t, 1, source=mala, kind="effect")
    assert t.remaining_hp == 4
    assert g.turn_flag(g.players[0], "arena_effect_damage")


def test_mala_sauce_needs_prior_arena_effect_damage():
    g = blank_game()
    mala = put(g, 0, "BS7-004")
    put(g, 1, "ST1-014")
    support(g, 0, "ST1-014")
    acts = [a for a in g.legal_actions(g.players[0]) if a.kind == "activate"]
    assert not acts
    g.set_turn_flag(g.players[0], "arena_effect_damage")
    acts = [a for a in g.legal_actions(g.players[0]) if a.kind == "activate"]
    assert acts and acts[0].source is mala


def test_once_per_turn():
    g = blank_game()
    put(g, 0, "BS4-013")                              # Crushed Pepper: R, ping 1, once/turn
    put(g, 1, "ST1-014", hp=6)
    support(g, 0, "ST1-014", "ST1-014")
    act = [a for a in g.legal_actions(g.players[0]) if a.kind == "activate"][0]
    g.do_action(g.players[0], act)
    assert not [a for a in g.legal_actions(g.players[0]) if a.kind == "activate"]


def test_shining_glitter_plays_from_support_and_triggers():
    g = blank_game()
    put(g, 0, "BS7-055")
    put(g, 1, "ST1-014")
    g.players[1].support = [SupportCard(C("ST1-014")), SupportCard(C("ST1-014"))]
    g.players[0].support = [SupportCard(C("BS7-044"))]     # Licorice in support
    act = [a for a in g.legal_actions(g.players[0]) if a.kind == "activate"][0]
    g.do_action(g.players[0], act)
    assert [c.card.name for c in g.players[0].battle][-1] == "Licorice Cookie"
    assert all(s.rested for s in g.players[1].support)    # Licorice rested 2 opp support
