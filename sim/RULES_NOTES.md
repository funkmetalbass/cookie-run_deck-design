# Rules reference for the simulator

Source: official Comprehensive Rules, rev. 1.8 — https://cookierun.gg/rules/comprehensive-rules/
This file is a paraphrased checklist of the rules the engine implements, with rule
numbers, plus every place the engine had to make an assumption. When a rule question
comes up, the official document wins; update the engine and this file together.

## Implemented rules

| Area | Rule | Engine behaviour |
|---|---|---|
| Defeat | 1-2-1-1-1 | Break area LV total >= 10 loses. |
| Defeat | 1-2-1-1-2 | No Cookie in battle area and no Cookie in hand loses. |
| Defeat | 1-2-1-1-3, 1-3-9-1 | Refresh with no LV.1+ Cookie in trash loses. |
| Defeat timing | 9-1-2 | Checked at rule processing, i.e. after each action/effect resolves. |
| Costs | 1-3-8-2 | Colored symbols need that color; {N} (Mix) takes any color. PURE support cards pay only {N}. |
| Paying | 2-5-2, 3-7-3 | Rest that many active support cards; the player picks which. |
| Support | 3-7-2-1 | Any card type can be support; it counts as 1 energy of its own color. |
| Battle area | 3-5-6 | Max 2 Cookies. |
| Stage area | 3-6-4-1 | Max 1 Stage; a new one trashes the old one. |
| Playing Cookies | 4-7-1, 6-5-2 | Free from hand (no printed cost); enters active (3-5-5) and can attack that turn (3-5-4). |
| HP | 3-10-1 | On play, HP cards = printed HP come face down from top of deck. |
| Damage | 4-6-2, 4-6-3 | Per point: flip top HP card, optional FLIP, card to trash. 0 HP = faint. |
| Faint | 3-8, 10-2-1 | Cookie card to break area, its HP stack and Equip to trash. |
| Setup | 5-2-1 | Draw 6, optional mulligan once (forced again if no Cookie), place 1 Cookie + HP. Setup Cookie is not "played". |
| Deck rules | 5-1-1 | 60 cards, <=16 FLIP, <=4 per card number, EXTRA deck <= 6. |
| Turn | 6-1-1 | Active, Draw, Support, Main, End. |
| Active | 6-2 | Un-rest battle, stage, support cards. |
| Draw | 6-3 | Draw 2; first player skips on turn 1. |
| Support | 6-4 | Optionally put 1 card from hand into support (face up, active). |
| Main | 6-5 | Play cards, Activate effects, battle — any order, any number. |
| First turn | 6-5-4-1 | First player cannot battle on turn 1. |
| EXTRA | 6-5-2-2 | Once per turn, one EXTRA/Awakened play if requirement met. (Not yet used by implemented decks.) |
| Battle | 7-1-1 | Rest an active Cookie, pay attack cost, choose 1 opposing Cookie. |
| Trap step | 7-1-2 | Defender may use one Trap (pay + trash), or a Blocker redirect. |
| Damage step | 7-1-3 | Attack damage = X + modifiers; then "Then" effects. |
| End battle | 7-1-4 | "During this battle" effects end. |
| Replacement | 9-6-1, 9-6-2 | After Cookies leave, turn player then non-turn player may play a Cookie from hand per departed Cookie. |
| Refresh | 9-3 | Deck empty when a card is needed: LV.1+ Cookie trash -> break area, shuffle trash into deck, continue. |
| Optional | 8-1-2, 10-2-4 | "can"/"up to" effects and "Then, <cost>" costs are optional. |
| Once per turn | 10-1-6 | Per card instance; a card that changes zone is a new instance. |
| End phase | 6-6 | "This turn" effects expire; "opponent's next turn" effects expire at the end of that turn. |

## Card text conventions found in the data

| Text | Meaning used by the engine |
|---|---|
| `{ap}` | On Play |
| `{mob}` | Activate (Main Phase) |
| `{t1}` | Once Per Turn |
| `{mt}` | Continuous / Your Turn static ability |
| `{bl}` | Blocker |
| `{da}` | "deals damage" icon before X |
| `<...>`, `《...》` | Cost |
| Type `FLIP` | A Cookie with a FLIP ability (has LV, HP, attack); counts as a Cookie everywhere. |
| `【Special Play】` | Cookie can only be played by paying its Special Play requirement (4-10), never normally or as a setup Cookie. |
| Item/Trap/Stage cost | Read from `attackText`, or from `description` when that is empty (BS11 cards). |

## Assumptions to confirm

1. **Playing a Cookie is free.** The rules give no Cookie play cost; the only limit is the
   2-Cookie battle area.
2. **"Gains +1 HP"** = place the top card of the deck face down on top of that Cookie's HP stack.
3. **A FLIP on the last HP card** resolves before the faint check, so a "+1 HP" FLIP saves the Cookie.
4. **"Your break area is LV.X or higher"** counts your own fainted Cookies.
5. **Effect damage source.** "If your Arena Cookie has dealt effect damage" only counts damage whose
   source is a Cookie with the Arena keyword. Item/Trap/Stage damage does not count.
6. **Attack "Then, <cost> Deals 1 damage."** hits the same target as the attack.
7. **Breath of the Flute** checks "fainted during this battle" when it is activated in the Trap step,
   which is before damage, so it almost never does anything. Implemented literally.
8. **Divine Light Crystal**: damage that would take the last HP card is ignored for the rest of the battle.
9. Rules 1-3-9-2 and 9-2-1-3 disagree on what happens if both players fail Refresh; the engine
   makes the player who is refreshing lose.
10. **Hand size** has no limit (not covered by the rules page).
11. A game that reaches 200 turns is recorded as a draw (safety stop, not a rule).
12. **FLIP text that repeats the attack** (Wizard P-057, Popping Candy P-069, Angel P-061 show only
    "<cost> attack name"): pay the cost, deal the attack's damage to one opposing Cookie. Angel's
    attack "Then" part is not repeated.
13. **Effect moves to the break area count as fainting** (Olive, Timekeeper, Stormbringer, Cream Jelly
    Worm), so "when this Cookie faints" triggers. Moves to the trash or deck do not.
14. **"Does not have 【Skill】"** (Cream Jelly Worm) = the card has no named skill ({sk} ...) in the data.
15. **Windswept Valley** triggers whenever one of the *opponent's* Cookies goes from their battle area
    to the trash by an effect, whoever caused it.
16. **Special Play costs** (sacrificing your own Cookies) open battle-area slots like any other
    departure, so the turn player may fill them.
17. **Cream Soda's "when your opponent's Cookie attacks"** is offered in the Trap step as an
    alternative to a Trap (7-1-2 lets the defender do one or the other).
18. **Pom-pom Dough's lock** ("your opponent cannot activate On Play for LV.2+ Cookies") lasts the
    rest of your turn, so it only affects replacement plays your opponent makes on your turn.
19. **Pastel Meringue Cookie (BS12-006)** lists "<Set 1 【Arena】 Cookie in your battle area as active.>"
    as a cost. Read literally: it can only be used when one of your Arena Cookies is rested, and it
    un-rests that Cookie (so it can attack again). If the real card says "rest", this makes it too strong.
20. **Bell Pepper Cookie (P-099)** has "Draw up to 1 card" inside its attack text and no FLIP text in
    the data; treated as a FLIP "draw up to 1", like the other FLIP Cookies.
21. **Crushed Pepper Cookie (BS7-015)**'s "Then, ... deals 2 damage" hits the attacked Cookie as
    effect damage (so it counts as Arena effect damage).
