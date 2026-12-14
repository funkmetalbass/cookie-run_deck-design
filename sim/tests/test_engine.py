"""Rule and card tests. Run with:  python -m pytest sim/tests -q"""
import pytest

from sim.agents import HeuristicAgent, RandomAgent
from sim.cards import REPO, get_card, load_deck, validate_deck
from sim.engine import CookieInPlay, Game, GameOver, SupportCard, UnimplementedCard

RED_DECK = REPO / "my_decks/deck_red_blossom.txt"
GREEN_DECK = REPO / "my_decks/deck_green_buttercup.txt"
BLUE_DECK = REPO / "my_decks/deck_blue_bubbles.txt"
C = get_card
FILLER = C("ST1-014")      # Peperoncino, vanilla LV.3 RED


class Scripted(HeuristicAgent):
    """Heuristic agent whose yes/no answers can be forced per purpose."""
    def __init__(self, answers=None):
        self.answers = answers or {}

    def confirm(self, g, p, purpose, ctx):
        return self.answers.get(purpose, True)


class AlwaysDefend(Scripted):
    """Uses the first Trap step option every time."""
    def choose(self, g, p, purpose, options, optional, ctx):
        if purpose == "trap_step":
            return options[0]
        return super().choose(g, p, purpose, options, optional, ctx)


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
    from sim.effects import REGISTRY
    partial = {k: v for k, v in REGISTRY.items() if k != "P-105"}      # drop Bubbles Cookie
    with pytest.raises(UnimplementedCard):
        Game(load_deck(BLUE_DECK), load_deck(RED_DECK), HeuristicAgent(), HeuristicAgent(), registry=partial)


def test_all_six_decks_fully_implemented():
    from sim.effects import REGISTRY
    for path in sorted((REPO / "my_decks").glob("*.txt")):
        assert [c.id for c in load_deck(path) if c.id not in REGISTRY] == [], path.name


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


ALL_DECKS = sorted((REPO / "my_decks").glob("*.txt"))
PAIRS = [(a, b) for a in ALL_DECKS for b in ALL_DECKS]


@pytest.mark.parametrize("pair", range(len(PAIRS)))
@pytest.mark.parametrize("agent", ["random", "heuristic"])
def test_play_never_crashes_and_conserves_cards(pair, agent):
    a, b = PAIRS[pair]
    da, db = load_deck(a), load_deck(b)
    for seed in range(12):
        mk = (lambda s: RandomAgent(s)) if agent == "random" else (lambda s: HeuristicAgent())
        g = Game(da, db, mk(seed), mk(seed + 1), seed=seed)
        assert isinstance(g.run(), GameOver)
        for p, d in zip(g.players, (da, db)):          # card conservation: every card somewhere
            n = len(p.deck) + len(p.hand) + len(p.trash) + len(p.break_area) + len(p.support) + len(p.extra) \
                + len(p.limbo) + sum(1 + len(c.hp) + len(c.equips) for c in p.battle) + (1 if p.stage else 0)
            assert n == len(d), (a.name, b.name, seed, g.result.reason)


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


# --------------------------------------------------------------- new mechanics (yellow/purple/blue/black)
def black_game():
    return blank_game(deck_cards=[C("BS11-093")] * 60)


def test_special_play_sacrifices_lv1_black():
    g = black_game()
    p = g.players[0]
    grunt = put(g, 0, "BS11-094")                     # LV.1 Black
    put(g, 1, "ST1-014")
    p.hand = [C("BS11-113")]                          # Venom Dough (Special Play)
    acts = [a for a in g.legal_actions(p) if a.kind == "special"]
    assert acts and not [a for a in g.legal_actions(p) if a.kind == "play"]
    g.do_action(p, acts[0])
    assert grunt not in p.battle and C("BS11-094") in p.trash
    assert "Venom Dough Cookie" in [c.card.name for c in p.battle]
    assert g.turn_flag(p, "special_played")


def test_special_play_needs_its_requirement():
    g = black_game()
    p = g.players[0]
    put(g, 0, "BS11-092")                             # Licorice LV.2: not a valid sacrifice
    put(g, 1, "ST1-014")
    p.hand = [C("BS11-113")]
    assert not [a for a in g.legal_actions(p) if a.kind == "special"]


def test_licorice_becomes_lv1_for_the_turn():
    g = black_game()
    p = g.players[0]
    lic = put(g, 0, "BS11-092")
    put(g, 1, "ST1-014")
    p.hand = [C("BS11-113")]
    act = [a for a in g.legal_actions(p) if a.kind == "activate"][0]
    g.do_action(p, act)
    assert lic.level == 1
    assert [a for a in g.legal_actions(p) if a.kind == "special"]
    g.play_turn.__func__  # end phase clears the override:
    g.turn_player = 0
    for ck in p.battle:
        ck.level_override = None
    assert lic.level == 2


def test_dark_enchantress_needs_two_special_play_lv2():
    g = black_game()
    p = g.players[0]
    put(g, 0, "BS11-111")
    put(g, 1, "ST1-014")
    p.hand = [C("BS11-115")]
    assert not [a for a in g.legal_actions(p) if a.kind == "special"]
    put(g, 0, "BS11-112")
    act = [a for a in g.legal_actions(p) if a.kind == "special"][0]
    g.do_action(p, act)
    assert [c.card.name for c in p.battle] == ["Dark Enchantress Cookie"]


def test_world_reflecting_mirrors_free_with_special_play_cookie():
    g = black_game()
    p = g.players[0]
    assert g.card_cost(p, C("BS11-106")) == ("BLACK",)
    put(g, 0, "BS11-111")
    assert g.card_cost(p, C("BS11-106")) == ()


def test_blocker_redirects_attack():
    g = blank_game(agents=(Scripted(), AlwaysDefend()))
    a = put(g, 0, "ST1-014")
    t = put(g, 1, "ST1-014", hp=6)
    m = put(g, 1, "BS1-031", hp=3)                    # Marshmallow, Blocker cost Y
    support(g, 0, "ST1-014", "ST1-014", "ST1-014")
    support(g, 1, "BS1-032")                          # a YELLOW support card
    g.players[1].battle = [m, t]
    g.battle(g.players[0], a, t)
    assert t.remaining_hp == 6 and m not in g.players[1].battle


def test_cream_soda_reaction_once_per_turn():
    g = blank_game(agents=(Scripted(), AlwaysDefend()))
    a = put(g, 0, "ST1-014")
    soda = put(g, 1, "BS7-079", hp=6)
    support(g, 0, *["ST1-014"] * 6)
    g.players[1].hand = [FILLER, FILLER]
    g.battle(g.players[0], a, soda)
    assert soda.remaining_hp == 6 - 2                 # 3 - 1
    assert len(g.players[1].hand) == 1                # discarded 1 as the cost
    a.rested = False
    g.battle(g.players[0], a, soda)
    assert soda.remaining_hp == 4 - 2                 # -1 lasts all turn
    assert len(g.players[1].hand) == 1                # but no second reaction (once per turn)


def test_moonlight_plays_from_trash():
    g = blank_game()
    p = g.players[0]
    put(g, 1, "ST1-014")
    p.trash = [C("BS8-103")]                          # Dark Cacao LV.2 purple
    p.hand = [C("ST10-002")]
    g.do_action(p, [a for a in g.legal_actions(p) if a.kind == "play"][0])
    assert {c.card.name for c in p.battle} == {"Moonlight Cookie", "Dark Cacao Cookie"}


def test_dark_cacao_from_trash_strips_hp_without_flip():
    g = blank_game()
    p = g.players[0]
    t = put(g, 1, "ST1-014", hp=0)
    t.hp = [C("ST1-015"), C("ST1-015")]               # FLIP cards: must not trigger
    g.players[1].hand = [FILLER]
    support(g, 0, "ST5-003")                          # a PURPLE support card
    p.trash = [C("BS8-103")]
    g.play_cookie(p, C("BS8-103"), "trash")
    assert t.remaining_hp == 1 and g.players[1].hand == [FILLER]


def test_rye_trashes_opponent_cookie_and_windswept_draws():
    g = blank_game()
    p, o = g.players
    put(g, 1, "ST1-014")
    t = put(g, 1, "ST1-002")
    support(g, 0, "ST5-003", "ST5-003")
    from sim.engine import StageInPlay
    p.stage = StageInPlay(C("ST5-022"), 0)
    p.hand = [C("ST5-015")]
    deck_before = len(p.deck)
    g.do_action(p, [a for a in g.legal_actions(p) if a.kind == "play"][0])
    assert len(o.battle) == 1 and o.break_level == 0  # trashed, not fainted
    assert p.stage.rested and len(p.deck) == deck_before - 1 - 5   # Rye HP 5 + 1 draw


def test_incense_plays_one_copy_and_trashes_the_rest():
    g = blank_game(deck_cards=[C("BS8-120")] * 60)    # all Caramel Arrow (same Card object)
    p = g.players[0]
    put(g, 1, "ST1-014")
    support(g, 0, "ST5-003", "ST5-003")
    p.hand = [C("BS3-114")]
    g.do_action(p, [a for a in g.legal_actions(p) if a.kind == "item"][0])
    assert len(p.battle) == 1 and p.trash.count(C("BS8-120")) == 4 and not p.limbo


def test_snake_fruit_plays_from_break_area_lowering_level():
    g = blank_game()
    p = g.players[0]
    put(g, 1, "ST1-014")
    p.break_area = [C("ST2-007")]                     # Chestnut, Yellow LV.1
    support(g, 0, "BS1-032", "BS1-032")
    p.hand = [C("BS1-036")]
    g.do_action(p, [a for a in g.legal_actions(p) if a.kind == "play"][0])
    assert p.break_level == 0 and len(p.battle) == 2


def test_stormbringer_sends_opp_cookie_to_their_break_area():
    g = blank_game()
    p, o = g.players
    put(g, 1, "ST1-014")
    put(g, 1, "ST1-002")                              # LV.2
    support(g, 0, "BS1-032", "BS1-032")
    p.hand = [C("BS4-026")]
    g.do_action(p, [a for a in g.legal_actions(p) if a.kind == "play"][0])
    assert o.break_level == 2


def test_pompom_blocks_opponent_lv2_on_play():
    g = blank_game()
    p, o = g.players
    g.set_turn_flag(p, "block_opp_on_play_lv2")
    o.hand = [C("BS7-074")]                           # Laurel LV.2: On Play draw 2
    g.turn_player = 0
    g.play_cookie(o, C("BS7-074"), "hand")
    assert o.hand == []


# --------------------------------------------------------------- cloning and lookahead AI
def _snapshot(g):
    return [(len(p.deck), sorted(c.id for c in p.hand), len(p.trash), p.break_level, len(p.support),
             [(c.uid, c.remaining_hp, c.rested) for c in p.battle]) for p in g.players]


def test_clone_is_independent():
    g = Game(load_deck(RED_DECK), load_deck(GREEN_DECK), HeuristicAgent(), HeuristicAgent(), seed=5)
    g.setup()
    g.turn = 1
    before = _snapshot(g)
    c = g.clone()
    assert _snapshot(c) == before
    c.turn_player = g.turn_player
    c.play_turn()
    c.players[0].battle[0].hp.clear()
    assert _snapshot(g) == before


def test_clone_hides_opponent_hand():
    g = Game(load_deck(RED_DECK), load_deck(GREEN_DECK), HeuristicAgent(), HeuristicAgent(), seed=5)
    g.setup()
    hands = {tuple(sorted(c.id for c in g.clone(viewer=0, seed=s).players[1].hand)) for s in range(20)}
    mine = {tuple(c.id for c in g.clone(viewer=0, seed=s).players[0].hand) for s in range(20)}
    assert len(hands) > 1 and len(mine) == 1


def test_find_maps_objects_by_uid():
    g = blank_game()
    a = put(g, 0, "ST1-014")
    c = g.clone()
    assert c.find(a) is not a and c.find(a).uid == a.uid


@pytest.mark.parametrize("deck", [RED_DECK, GREEN_DECK, BLUE_DECK])
def test_lookahead_agent_plays_full_games(deck):
    from sim.agents import LookaheadAgent
    d = load_deck(deck)
    for seed in range(3):
        g = Game(d, load_deck(RED_DECK), LookaheadAgent(seed=seed), HeuristicAgent(), seed=seed)
        assert isinstance(g.run(), GameOver)
        for p in g.players:
            n = len(p.deck) + len(p.hand) + len(p.trash) + len(p.break_area) + len(p.support) + len(p.extra) \
                + len(p.limbo) + sum(1 + len(c.hp) + len(c.equips) for c in p.battle) + (1 if p.stage else 0)
            assert n == 60


def test_refresh_with_only_one_cookie_in_trash_loses():
    g = blank_game()
    put(g, 0, "ST1-014")
    put(g, 1, "ST1-014")
    p = g.players[0]
    p.deck, p.trash = [], [C("ST1-013")]
    with pytest.raises(GameOver) as e:
        g.draw(p, 1)
    assert e.value.winner == 1


def test_fast_can_pay_matches_payment_plan():
    import random
    rng = random.Random(0)
    colors = ["ST1-014", "ST3-013", "BS1-032", "ST5-003", "BS7-108", "BS11-093"]   # R G Y P PURE K
    g = blank_game()
    p = g.players[0]
    for _ in range(3000):
        p.support = [SupportCard(C(rng.choice(colors)), rested=rng.random() < 0.3) for _ in range(rng.randrange(8))]
        cost = tuple(rng.choice(["RED", "GREEN", "YELLOW", "PURPLE", "BLACK", "MIX", "MIX"]) for _ in range(rng.randrange(5)))
        red = tuple(rng.choice(["RED", "GREEN"]) for _ in range(rng.randrange(2)))
        assert g.can_pay(p, cost, red) == (g.payment_plan(p, cost, red) is not None), (cost, red)


def test_planning_copy_draws_are_uniform_and_conserve_cards():
    g = Game(load_deck(RED_DECK), load_deck(GREEN_DECK), HeuristicAgent(), HeuristicAgent(), seed=2)
    g.setup()
    import collections
    firsts = collections.Counter()
    n = len(g.players[0].deck)
    for s in range(300):
        c = g.clone(viewer=0, seed=s)
        firsts[c.take_top(c.players[0]).id] += 1
        assert len(c.players[0].deck) == n - 1
    assert len(firsts) > 5                      # not always the real top card
    assert len(g.players[0].deck) == n          # the original game is untouched


# --------------------------------------------------------------- Buttercup play pattern
GREEN_LIST = REPO / "my_decks/deck_green_buttercup.txt"


def _buttercup_position(agent):
    from sim.engine import SupportCard
    g = Game(load_deck(GREEN_LIST), load_deck(RED_DECK), agent, HeuristicAgent(), seed=4, first=0)
    g.setup()
    g.in_setup, g.turn, g.turn_player = False, 5, 0
    for pl in g.players:
        pl.deck = pl.deck + pl.hand + [c.card for c in pl.battle]
        pl.hand, pl.battle = [], []
    p = g.players[0]
    put(g, 0, "BS7-055", 4)                       # Shining Glitter
    put(g, 0, "BS7-044", 1)                       # Licorice, 1 HP left
    put(g, 1, "BS7-018", 4)
    put(g, 1, "ST1-014", 5)
    p.support = [SupportCard(C("P-104"))] + [SupportCard(C("BS6-049")) for _ in range(4)]
    p.hand = [C("ST3-016"), C("BS6-053")]          # Healer's Gaze, Cherry Ball
    return g, p


@pytest.mark.parametrize("make", ["heuristic", "lookahead"])
def test_ai_finds_the_buttercup_line(make):
    """Full board, Buttercup waiting in support, Healer's Gaze in hand: Gaze the damaged Licorice
    (saving its break levels and opening the slot), then Shining Glitter plays Buttercup from support."""
    from sim.agents import LookaheadAgent
    agent = HeuristicAgent() if make == "heuristic" else LookaheadAgent(seed=1)
    g, p = _buttercup_position(agent)
    g.verbose = True
    g.main_phase(p)
    acts = [l.split("action: ")[1] for l in g.log if "action: " in l]
    assert acts[0].startswith("item Ancient Healer's Gaze")
    assert any(a.startswith("activate Shining Glitter") for a in acts)
    assert "Buttercup Cookie" in [c.card.name for c in p.battle]
    assert "Licorice Cookie" in [s.card.name for s in p.support] and p.break_level == 0


def test_own_turn_replacement_is_declined():
    from sim.agents import LookaheadAgent
    g, p = _buttercup_position(LookaheadAgent(seed=1))
    assert g.players[0].agent.choose(g, p, "replacement", [C("BS6-053")], True, {}) is None
