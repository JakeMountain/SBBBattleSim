"""
What a copy or a transform takes along (Character.own_stats) and what a tribe change is (Action.tribe_shift).

The rules:
- Southern Siren's copy of a character is the character without what its own side lent it: the stats of auras and
  supports, and the tribes auras changed (Crown of Atlas' Good). A tribe the character has by itself stays, and an aura
  that changes no tribe (Trophy Hunter) takes none away.
- What a hero's aura gives is lent too (Big Bad Wolf's +5/+5), and the copy's own stats can be below zero: the
  game shows 0 Attack and 1 Health, and its new side's bonuses add to what it really has (game.log 2026-12-14 fight
  11, a Shrivelled golden Cupid under Big Bad Wolf; a shared game's golden Medusa, round 16).
- Tweedle Dee's Dum is made from Dee as it was, lent stats included (real fights, 2026-12-07 fight 22).
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

SIREN = 'SBB_CHARACTER_LOBO'
BEANS = 'SBB_SPELL_HERMESMAGICBEANS'  # (so the Siren attacks first)
NO_HERO = 'MISSING HERO'


def siren_copies(victim, others=(), treasures=(), hero=NO_HERO, golden=False, ally_hero=NO_HERO):
    """The copies a Siren makes of the character in the enemy's slot 1, which it slays."""
    player = make_player(characters=[make_character(id=SIREN, attack=50, health=50, golden=golden)], spells=[BEANS],
                         hero=ally_hero)
    enemy = make_player(characters=[victim, *others], treasures=list(treasures), hero=hero)
    fight(player, enemy, limit=1)
    return [char for char in player.valid_characters() if char.id != SIREN]


# What the enemy's side lends, the tribes a card has by itself, and what the board makes of them (the shown tribes).
TRIBE_AURAS = {
    'crown_of_atlas': dict(treasures=['SBB_TREASURE_CROWNOFATLAS'], own=['evil', 'animal'], shown={'good', 'animal'}),
    'corrupted_heartwood': dict(treasures=['SBB_TREASURE_CORRUPTEDHEARTWOOD'], own=['good', 'animal'],
                                shown={'evil', 'animal'}),
    'cursed_throne': dict(treasures=['SBB_TREASURE_CURSEDTHRONE'], own=['royal'], shown={'royal', 'monster'}),
    'the_world_tree': dict(treasures=['SBB_TREASURE_RADIANTPRISM'], own=['dwarf'],
                           shown={tribe.value for tribe in Tribe}),
    'beauty': dict(hero='SBB_HERO_PRINCESSBELLE', own=['good'], shown={'good', 'evil'}),
}


@pytest.mark.parametrize('golden', (False, True), ids=('siren', 'golden_siren'))
@pytest.mark.parametrize('aura', TRIBE_AURAS)
def test_a_copy_has_the_tribes_it_has_by_itself_not_those_its_side_lent_it(aura, golden):
    case = TRIBE_AURAS[aura]
    copies = siren_copies(make_character(position=1, attack=1, health=1, tribes=case['own']),
                          treasures=case.get('treasures', ()), hero=case.get('hero', NO_HERO), golden=golden)

    assert len(copies) == (2 if golden else 1)
    for copy in copies:
        assert {tribe.value for tribe in copy.tribes} == set(case['own'])


@pytest.mark.parametrize('aura', ('crown_of_atlas', 'corrupted_heartwood', 'the_world_tree'))
def test_a_copy_of_a_character_the_log_shows_with_the_tribes_lent_drops_them_too(aura):
    # (the board of a fight comes from a log: its tribes may already be what the aura made of them)
    case = TRIBE_AURAS[aura]
    cards = {'crown_of_atlas': 'SBB_CHARACTER_BLACKCAT', 'corrupted_heartwood': 'SBB_CHARACTER_GOODBOY',
             'the_world_tree': 'SBB_CHARACTER_BLACKCAT'}
    copies = siren_copies(make_character(id=cards[aura], position=1, attack=1, health=1, tribes=list(case['shown'])),
                          treasures=case['treasures'])

    copy, = copies
    expected = {'SBB_CHARACTER_BLACKCAT': {Tribe.EVIL, Tribe.ANIMAL},
                'SBB_CHARACTER_GOODBOY': {Tribe.GOOD, Tribe.ANIMAL}}[cards[aura]]
    assert copy.tribes == expected


def test_an_aura_that_changes_no_tribe_does_not_take_a_tribe_from_the_copy():
    # Trophy Hunter (Military Leader's hero) turns Last Breaths into Slays and gives +2 attack: no tribe changes.
    copies = siren_copies(make_character(id='SBB_CHARACTER_BLACKCAT', position=1, attack=3, health=1,
                                         tribes=['evil', 'animal', 'monster']), hero='SBB_HERO_MILITARYLEADER')

    copy, = copies
    assert copy.tribes == {Tribe.EVIL, Tribe.ANIMAL, Tribe.MONSTER}
    assert (copy.attack, copy.health) == (1, 1)  # (the +2 Attack was the hero's)


def test_a_copy_gets_back_the_tribes_every_aura_on_its_side_changed():
    # Crown turns Evil Animals Good, and Cursed Throne makes Royals Monsters: an Evil Royal Animal gets both.
    copies = siren_copies(make_character(position=1, attack=1, health=1, tribes=['evil', 'royal', 'animal']),
                          treasures=['SBB_TREASURE_CROWNOFATLAS', 'SBB_TREASURE_CURSEDTHRONE'])

    copy, = copies
    assert copy.tribes == {Tribe.EVIL, Tribe.ROYAL, Tribe.ANIMAL}


def test_a_copy_leaves_a_supports_stats_behind():
    copies = siren_copies(make_character(position=1, attack=1, health=4),
                          others=[make_character(id='SBB_CHARACTER_BABYROOT', position=5, attack=0, health=3)])

    copy, = copies
    assert (copy.attack, copy.health) == (1, 1)


@pytest.mark.parametrize('golden', (False, True))
def test_tweedle_dum_is_made_from_dee_with_what_lent_stats_it_had(golden):
    # The game's Dum came out with the Support (and aura) stats its Dee had; the support then gives the Dum its own.
    player = make_player(characters=[
        make_character(id='SBB_CHARACTER_TWEEDLEDEE', position=1, attack=10, health=6, golden=golden),
        make_character(id='SBB_CHARACTER_BABYROOT', position=5, attack=0, health=3),  # +3 Health support to slot 1
    ])
    enemy = make_player(characters=[make_character(attack=50, health=50)])
    fight(player, enemy, limit=1)

    dum = player.characters[1]
    assert dum.id == 'SBB_CHARACTER_TWEEDLEDUM'
    swapped = (6, 10) if not golden else (12, 20)  # (Dee's Health as Attack, her Attack as Health; golden doubles)
    assert (dum.attack, dum.health) == (swapped[0], swapped[1] + 3)


SHRIVEL = 'SBB_SPELL_ENFEEBLEMENT'

# A hero's aura: the hero, what it gives, and tribes it's given for. The enemy's character is logged with it.
HERO_AURAS = {
    'big_bad_wolf': ('SBB_HERO_BIGBADWOLF', (5, 5), ['dwarf']),
    'mrs_claus': ('SBB_HERO_MRSCLAUS', (1, 1), ['good']),
    'krampus': ('SBB_HERO_KRAMPUS', (1, 1), ['evil']),
    'trophy_hunter': ('SBB_HERO_MILITARYLEADER', (2, 0), ['dwarf']),  # (Last Breath characters: a Black Cat)
}


@pytest.mark.parametrize('golden', (False, True), ids=('siren', 'golden_siren'))
@pytest.mark.parametrize('aura', HERO_AURAS)
def test_a_copy_leaves_its_sides_hero_aura_behind(aura, golden):
    hero, (attack, health), tribes = HERO_AURAS[aura]
    card = 'SBB_CHARACTER_BLACKCAT' if aura == 'trophy_hunter' else ''
    copies = siren_copies(make_character(id=card, position=1, attack=4 + attack, health=4 + health, tribes=tribes),
                          hero=hero, golden=golden)

    assert len(copies) == (2 if golden else 1)
    for copy in copies:
        assert (copy.attack, copy.health) == (4, 4)


@pytest.mark.parametrize('golden', (False, True), ids=('siren', 'golden_siren'))
def test_a_copy_keeps_its_own_stats_below_zero_and_its_new_sides_bonuses_add_to_them(golden):
    # Our Shrivel takes the enemy's 5/20 to -7 Attack (shown 0): the copy keeps -7, and our Big Bad Wolf's +5 leaves
    # it at -2, still 0 Attack. (Shrivel's -12 Health is current Health, which a copy doesn't take: 20 + 5.)
    player = make_player(characters=[make_character(id=SIREN, attack=50, health=50, golden=golden)],
                         spells=[BEANS, SHRIVEL], hero='SBB_HERO_BIGBADWOLF')
    enemy = make_player(characters=[make_character(position=1, attack=5, health=20)])
    fight(player, enemy, limit=1)
    copies = [char for char in player.valid_characters() if char.id != SIREN]

    assert len(copies) == (2 if golden else 1)
    for copy in copies:
        assert (copy.attack, copy.health) == (0, 25)
        assert not copy.dead


def test_a_copy_with_its_own_health_below_one_gets_its_new_sides_health_on_top():
    # A 6/1 under its side's +1/+1 (brought down to 1 by a max Health cut, as Rotten Appletree's) is 5/0 by itself,
    # and our Big Bad Wolf's +5/+5 makes it 10/5, not 10/6 (a shared game's golden Medusa, own Health 1 - 3 = -2:
    # 19/1, then 19/4 under +6 Health).
    copy, = siren_copies(make_character(position=1, attack=6, health=1, tribes=['good']), hero='SBB_HERO_MRSCLAUS',
                         ally_hero='SBB_HERO_BIGBADWOLF')

    assert (copy.attack, copy.health) == (10, 5)


# What a side lends its starting characters is already in the stats they are given with. The last four are only known
# to be on once the board is there (Monkey's Paw: "if you started with fewer than 7"; Fallen Angel: "if you start with
# three Evil / Good characters").
LENT_FROM_THE_START = {
    'power_orb': (dict(treasures=['SBB_TREASURE_POWERSTONE']), ['evil'], 1, (1, 1)),
    'monkeys_paw': (dict(treasures=['SBB_TREASURE_HEXINGWAND']), ['evil'], 6, (5, 5)),
    'monkeys_paw_and_mimic': (dict(treasures=['SBB_TREASURE_HEXINGWAND', 'SBB_TREASURE_TREASURECHEST']), ['evil'], 6,
                              (10, 10)),
    'monkeys_paw_with_seven': (dict(treasures=['SBB_TREASURE_HEXINGWAND']), ['evil'], 7, (0, 0)),
    'fallen_angel_evil': (dict(hero='SBB_HERO_FALLENANGEL'), ['evil'], 3, (2, 0)),
    'fallen_angel_good': (dict(hero='SBB_HERO_FALLENANGEL'), ['good'], 3, (0, 2)),
}


@pytest.mark.parametrize('case', LENT_FROM_THE_START)
def test_a_copy_leaves_behind_what_its_side_lends_because_of_how_it_started(case):
    # Player-prev.log 2026-12-20 fight 10: a Baby Bear at 22/22, 5/5 of it Monkey's Paw's, was copied without the 5/5.
    side, tribes, count, (attack, health) = LENT_FROM_THE_START[case]
    victim, *others = [make_character(position=slot, attack=3 + attack, health=4 + health, tribes=tribes)
                       for slot in range(1, count + 1)]
    copy, = siren_copies(victim, others=others, **side)
    assert (copy.attack, copy.health) == (3, 4)


@pytest.mark.parametrize('owner', ('slayer', 'slain'))
def test_eye_of_ares_is_lent_to_both_sides_so_a_copy_has_it_once(owner):
    # "BOTH player's characters have +5 Attack": in the stats both boards start the fight with.
    eye = ['SBB_TREASURE_EYESOFARES']
    player = make_player(characters=[make_character(id=SIREN, attack=50, health=50)], spells=[BEANS],
                         treasures=eye if owner == 'slayer' else [])
    enemy = make_player(characters=[make_character(attack=8, health=4)], treasures=eye if owner == 'slain' else [])
    fight(player, enemy, limit=1)
    copy, = [char for char in player.valid_characters() if char.id != SIREN]
    assert (copy.attack, copy.health) == (8, 4)
