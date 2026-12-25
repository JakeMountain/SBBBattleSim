"""
What a bonus to a character's Attack and Health is, and how long it lasts (`OnBuff.bonuses`).

- Dubly ("Double bonuses to my Attack and Health", golden Triply: triple) multiplies every bonus: a Support's, an
  aura's, "this brawl" and permanent ones. When a bonus ends, the multiplied share ends with it: a Triply lost
  48 = 3 x 16 when the Fanny supporting it was turned into a Pig (Player.log 2026-12-09 fight 32).
- Dubly multiplies a debuff's amount too: an enemy Robin Wood's -7 Attack took a Dubly from 52/72 to 38/72 (Player.log
  2026-12-24 fight 35; Hatball says it isn't doubled). A stat reduced *to* 1 is 1: a Dubly 62/62 that attacked a Rotten
  Appletree was 62/1 (Player.log 2026-12-09 fight 28).
- For Burn Beard a debuff is not a bonus: it takes no Health for it (Shrivel took one from 27/63 to 15/51).
- Burn Beard ("Bonuses to my Attack also add to my Health", golden: double) keeps that Health as long as the Attack
  bonus lasts: when the Sporko (+4 Attack Support) behind a Burn Beard died, it went from 32/50 to 28/46 (a shared
  game's log). A damaged one keeps its current health unless it is above the new max, as for any bonus that ends.
- Within a brawl, a "this brawl" bonus is kept like a permanent one, by a character Phoenix Feather brings back too:
  a Nian died 36/25 with Good Boy's this-brawl bonus and came back 36/25 (a shared game's log). The two differ only
  after the brawl (Kidnap, the shop).
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason, Aura, Buff, Damage, Support
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

DUBLY = 'SBB_CHARACTER_DUMBLEDWARF'
BURN_BEARD = 'SBB_CHARACTER_BURNINGTREE'


def multiple(golden):
    """How many times over Dubly gets a bonus: double, golden (Triply) triple."""
    return 3 if golden else 2


def lone(card, golden=False, attack=10, health=10):
    """A player with one character in slot 1 (plus a filler supporter in slot 5, to give Supports from)."""
    player = make_player(characters=[
        make_character(id=card, position=1, attack=attack, health=health, golden=golden),
        make_character(position=5, attack=1, health=1),
    ])
    return player, player.characters[1], player.characters[5]


def bonus(kind, giver, target, attack, health):
    """A bonus of `kind` given by `giver` to `target`, applied. Returns the action, to end it with."""
    if kind == 'support':
        action = Support(source=giver, attack=attack, health=health, targets=[target])
    elif kind == 'aura':
        action = Aura(source=giver, attack=attack, health=health, targets=[target])
    else:  # 'this brawl' and 'permanently' are the same Buff within a brawl
        action = Buff(reason=ActionReason.TEST, source=giver, attack=attack, health=health, targets=[target])
    action.execute()
    return action


# Dubly: bonuses multiplied, the multiplied share taken back with them


@pytest.mark.parametrize('golden', [False, True])
@pytest.mark.parametrize('kind', ['support', 'aura', 'this brawl'])
def test_dubly_multiplies_every_bonus(kind, golden):
    player, dubly, giver = lone(DUBLY, golden)

    bonus(kind, giver, dubly, 4, 4)

    gained = 4 * multiple(golden)
    assert (dubly.attack, dubly.health) == (10 + gained, 10 + gained)


@pytest.mark.parametrize('golden', [False, True])
@pytest.mark.parametrize('kind', ['support', 'aura'])
def test_dubly_loses_the_multiplied_bonus_when_it_ends(kind, golden):
    player, dubly, giver = lone(DUBLY, golden)
    given = bonus(kind, giver, dubly, 16, 16)

    given.roll_back()

    assert (dubly.attack, dubly.health) == (10, 10)


def test_triply_loses_three_times_a_support_that_ends():
    """Player.log 2026-12-09 fight 32: 127/127 down to 79/79 when a 16/16 support ended."""
    player, triply, giver = lone(DUBLY, golden=True, attack=79, health=79)
    support = bonus('support', giver, triply, 16, 16)
    assert (triply.attack, triply.health) == (127, 127)

    support.roll_back()

    assert (triply.attack, triply.health) == (79, 79)


def robin_wood(golden, golden_robin=False):
    """An enemy Robin Wood: the strongest enemy (Dubly, alone) gets -7 Attack (golden: -14) as the brawl starts."""
    player = make_player(characters=[make_character(id=DUBLY, position=1, attack=60, health=60, golden=golden)])
    enemy = make_player(characters=[make_character(id='SBB_CHARACTER_ROBINWOOD', position=1, attack=1, health=1,
                                                   golden=golden_robin)])
    fight(player, enemy, limit=0)
    return player.characters[1], (60 - (14 if golden_robin else 7) * multiple(golden), 60)


def golden_robin_wood(golden):
    return robin_wood(golden, golden_robin=True)


def shrivel(golden):
    """An enemy's Shrivel: -12/-12 on a random enemy. Its -12 Health comes off current Health like damage: it stays 12.
    Hypothesis: no log has a Shrivel on a Dubly."""
    player = make_player(characters=[make_character(id=DUBLY, position=1, attack=60, health=60, golden=golden)])
    enemy = make_player(characters=[make_character(position=1)], spells=['SBB_SPELL_ENFEEBLEMENT'])
    fight(enemy, player, limit=0)
    return player.characters[1], (60 - 12 * multiple(golden), 48)


def poison_apple(golden):
    """An enemy's Poison Apple: a random enemy's Health becomes 1."""
    player = make_player(characters=[make_character(id=DUBLY, position=1, attack=30, health=30, golden=golden)])
    enemy = make_player(characters=[make_character(position=1)], spells=['SBB_SPELL_POISONAPPLE'])
    fight(enemy, player, limit=0)
    return player.characters[1], (30, 1)


def fog(golden):
    """An enemy's Fog: a random Ranged enemy's Attack becomes 1."""
    player = make_player(characters=[make_character(id=DUBLY, position=1, attack=30, health=30, golden=golden)])
    player.characters[1].ranged = True
    enemy = make_player(characters=[make_character(position=1)], spells=['SBB_SPELL_FOG'])
    fight(enemy, player, limit=0)
    return player.characters[1], (1, 30)


def rotten_appletree(golden):
    """Attacking a Rotten Appletree: the attacker's Health becomes 1 first (Player.log 2026-12-09 fight 28: a Dubly
    62/62 was 62/1 and attacked)."""
    player = make_player(characters=[make_character(id=DUBLY, position=1, attack=30, health=30, golden=golden)],
                         treasures=["SBB_TREASURE_HERMES'BOOTS"])  # (attacks first)
    enemy = make_player(characters=[make_character(id='SBB_CHARACTER_ROTTENAPPLETREE', position=1, attack=0,
                                                   health=100)])
    fight(player, enemy, limit=1)
    return player.characters[1], (30, 1)


@pytest.mark.parametrize('golden', [False, True])
@pytest.mark.parametrize('debuff', [robin_wood, golden_robin_wood, shrivel], ids=lambda debuff: debuff.__name__)
def test_dubly_multiplies_the_amount_of_a_debuff(debuff, golden):
    dubly, stats = debuff(golden)

    assert (dubly.attack, dubly.health) == stats


@pytest.mark.parametrize('golden', [False, True])
@pytest.mark.parametrize('debuff', [poison_apple, fog, rotten_appletree], ids=lambda debuff: debuff.__name__)
def test_a_stat_of_dubly_reduced_to_one_is_one(debuff, golden):
    dubly, stats = debuff(golden)

    assert dubly is not None and not dubly.dead
    assert (dubly.attack, dubly.health) == stats


# Burn Beard: Health for an Attack bonus, for as long as the bonus lasts


def burn_beard_health(golden):
    """How much Health Burn Beard takes for each point of Attack bonus: 1, golden 2."""
    return 2 if golden else 1


@pytest.mark.parametrize('golden', [False, True])
@pytest.mark.parametrize('kind', ['support', 'aura', 'this brawl'])
def test_burn_beard_takes_health_for_an_attack_bonus(kind, golden):
    player, burn_beard, giver = lone(BURN_BEARD, golden, attack=4, health=20)

    bonus(kind, giver, burn_beard, 3, 0)

    assert (burn_beard.attack, burn_beard.health) == (7, 20 + 3 * burn_beard_health(golden))


@pytest.mark.parametrize('golden', [False, True])
@pytest.mark.parametrize('kind', ['support', 'aura'])
def test_burn_beards_health_ends_with_the_attack_bonus_that_gave_it(kind, golden):
    """Probe F of the Hatball audit: a +3 Attack Support whose supporter dies leaves Burn Beard 4/20, not 4/23."""
    player, burn_beard, giver = lone(BURN_BEARD, golden, attack=4, health=20)
    given = bonus(kind, giver, burn_beard, 3, 0)

    given.roll_back()

    assert (burn_beard.attack, burn_beard.health) == (4, 20)


@pytest.mark.parametrize('golden', [False, True])
def test_a_damaged_burn_beard_keeps_its_current_health_when_an_attack_bonus_ends(golden):
    """A shared game's log: a damaged Burn Beard 110/111 (max 126) was 106/111 when its +4 Attack Sporko died."""
    player, burn_beard, giver = lone(BURN_BEARD, golden, attack=10, health=100)
    support = bonus('support', giver, burn_beard, 4, 0)
    max_with_it = 100 + 4 * burn_beard_health(golden)
    assert burn_beard.max_health == max_with_it
    Damage(reason=ActionReason.TEST, source=giver, targets=[burn_beard], damage=15).execute()

    support.roll_back()

    assert (burn_beard.attack, burn_beard.max_health, burn_beard.health) == (10, max_with_it - 4 * burn_beard_health(golden),
                                                                              max_with_it - 15)


@pytest.mark.parametrize('golden', [False, True])
def test_burn_beard_takes_health_for_the_round_tables_attack(golden):
    """Hatball: "If The Round Table increases Burn Beard's Attack, Burn Beard also gains that much Health." Its Attack
    becomes its Health (20), +16 Attack."""
    player = make_player(characters=[make_character(id=BURN_BEARD, position=1, attack=4, health=20, golden=golden,
                                                    tribes=[Tribe.EVIL, Tribe.TREANT])],
                         treasures=['SBB_TREASURE_THEROUNDTABLE'])
    fight(player, make_player(), limit=0)

    burn_beard = player.characters[1]
    assert (burn_beard.attack, burn_beard.health) == (20, 20 + 16 * burn_beard_health(golden))


# "This brawl": kept within the brawl, through a Phoenix Feather return too


def jacks_jumping_beans():
    """At the start of each brawl, give one of your characters +4/+4 this brawl."""
    return dict(treasures=["SBB_TREASURE_JACK'SJUMPINGBEANS"]), (4, 4)


def ugly_gosling_helm():
    """At the start of each brawl, give your lowest attack character +10/+10 this brawl."""
    return dict(treasures=['SBB_TREASURE_HELMOFTHEUGLYGOSLING']), (10, 10)


def spear_of_achilles():
    """When one of your characters attacks, give it +7/+7 this brawl."""
    return dict(treasures=['SBB_TREASURE_SPEAROFACHILLES']), (7, 7)


def ride_of_the_valkyries():
    """Give your characters +4 Attack this brawl (cast at the start of the brawl, e.g. by a Deck of Many Things: one
    held in the Spell zone is already on the board a fight starts from)."""
    return dict(cast=['SBB_SPELL_RIDEOFTHEVALKYRIES']), (4, 0)


@pytest.mark.parametrize('source', [jacks_jumping_beans, ugly_gosling_helm, spear_of_achilles, ride_of_the_valkyries],
                         ids=lambda source: source.__name__)
def test_phoenix_feather_brings_a_character_back_with_its_this_brawl_bonuses(source):
    extra, (attack, health) = source()
    treasures = ['SBB_TREASURE_PHOENIXFEATHER', "SBB_TREASURE_HERMES'BOOTS"] + extra.get('treasures', [])
    player = make_player(characters=[make_character(position=1, attack=50, health=5)], treasures=treasures,
                         spells=extra.get('spells', []))
    enemy = make_player(characters=[make_character(position=1, attack=100, health=1000)])
    char = player.characters[1]
    for spell_id in extra.get('cast', []):
        player.cast_spell(spell_id)

    fight(player, enemy, limit=1)

    assert player.characters[1] is char and not char.dead  # (died and came back)
    assert (char.attack, char.health) == (50 + attack, 5 + health)
