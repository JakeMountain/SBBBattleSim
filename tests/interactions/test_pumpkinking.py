import random

import pytest

from sbbbattlesim import fight
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player


@pytest.mark.parametrize('golden', (True, False))
def test_lonely_pumpkin_dying(golden):
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_PUMPKINKING', position=1, tribes=[Tribe.EVIL], golden=golden),
        ],
    )
    enemy = make_player(
        characters=[make_character(attack=500, health=500)],
    )
    pk = player.characters[1]
    fight(player, enemy, limit=1)


    summoned_unit = player.characters[1]
    assert summoned_unit is not pk
    assert summoned_unit._level == 5
    if golden:
        assert summoned_unit.attack == summoned_unit._attack * 2
        assert summoned_unit.health == summoned_unit._health * 2


def test_pumpkin_with_friends_dying():
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_PUMPKINKING', position=7, tribes=[Tribe.EVIL]),
            make_character(position=1, tribes=[Tribe.EVIL]),
            make_character(position=2, tribes=[Tribe.EVIL]),
            make_character(position=3, tribes=[Tribe.EVIL]),
            make_character(position=4, tribes=[Tribe.EVIL]),
        ],
    )
    enemy = make_player(
        characters=[make_character(attack=500, health=500)],
    )
    pk = player.characters[1]

    player.characters[1]._level = 2
    player.characters[2]._level = 3
    player.characters[3]._level = 4
    player.characters[4]._level = 5

    fight(player, enemy, limit=5)


    assert player.characters[1]._level == 1
    assert player.characters[2]._level == 2
    assert player.characters[3]._level == 3
    assert player.characters[4]._level == 4

@pytest.mark.parametrize('golden', (True, False))
def test_pumpkin_summoning_cats(golden):
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_PUMPKINKING', position=5, tribes=[Tribe.EVIL], golden=golden),
            make_character(position=1, _level=2, tribes=[Tribe.EVIL]),
        ],
    )
    enemy = make_player(
        characters=[make_character(attack=500, health=500)],
    )
    pk = player.characters[1]
    fight(player, enemy, limit=2)


    summoned_unit = player.characters[1]
    assert summoned_unit, [i.pretty_print() for i in player.valid_characters()]
    assert summoned_unit.id == "SBB_CHARACTER_CAT"
    assert summoned_unit.golden == golden


@pytest.mark.parametrize('golden', (True, False))
@pytest.mark.parametrize('r', range(30))
def test_pumpkin_summoning_two_cats(golden, r):
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_PUMPKINKING', position=5, tribes=[Tribe.EVIL], golden=golden),
            make_character(id='SBB_CHARACTER_BLACKCAT', position=1, _level=2, tribes=[Tribe.EVIL]),
            make_character(id='SBB_CHARACTER_PROSPERO', position=7)
        ],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    enemy = make_player(
        characters=[make_character(attack=500, health=500)],
    )
    player.characters[5]._level = 0  # hacky fix
    pk = player.characters[1]
    fight(player, enemy, limit=3)

    for pos in [1, 2]:
        summoned_unit = player.characters[pos]
        assert summoned_unit, [i.pretty_print() for i in player.valid_characters()]
        assert summoned_unit.id == "SBB_CHARACTER_CAT"
        assert summoned_unit.golden == golden
        assert summoned_unit.health == (8 if golden else 6)
        assert summoned_unit.attack == (8 if golden else 6)


BEANS = 'SBB_SPELL_HERMESMAGICBEANS'  # (so its player attacks first)
EVIL = dict(attack=1, health=1, tribes=['evil', 'monster'])


def levels(player, *slots):
    return [player.characters[slot] and player.characters[slot]._level for slot in slots]


@pytest.mark.parametrize('r', range(5))
def test_those_that_died_in_its_own_slot_come_right_after_its_own(r):
    """A level 3 dies in slot 6, then a Croc in slot 7 gives the Pumpkin, which dies there too. The Pumpkin's own
    summon takes slot 7 and the Croc's (level 5 too) the next one, 6, though the level 3 died there and before it: its
    level 2 has to go elsewhere. (croc-bait-eleven round 12, and 11 Last Breaths in record files.)"""
    player = make_player(characters=[
        make_character(id='SBB_CHARACTER_NIGHTSTALKER', position=6, **EVIL),
        make_character(id='SBB_CHARACTER_CAPTAINCROC', position=7, **EVIL,
                       swallowed=[make_character(id='SBB_CHARACTER_PUMPKINKING', **EVIL)]),
    ], spells=[BEANS])
    enemy = make_player(characters=[make_character(attack=500, health=5000)])
    fight(player, enemy, limit=3)

    assert levels(player, 6, 7) == [5, 5]
    assert sorted(char._level for char in player.valid_characters()) == [2, 5, 5]


def test_the_others_come_in_the_order_they_died_not_slot_by_slot():
    """A level 6 dies in slot 1, a level 3 in slot 2, then a level 5 in slot 1 (it came out of the first, a Croc). The
    level 3's summon comes before the level 5's, so it gets slot 2. (4 Last Breaths in record files.)"""
    for seed in range(50):
        player = make_player(characters=[
            make_character(id='SBB_CHARACTER_CAPTAINCROC', position=1, **EVIL,
                           swallowed=[make_character(id='SBB_CHARACTER_LOBO', **EVIL)]),
            make_character(id='SBB_CHARACTER_NIGHTSTALKER', position=2, **EVIL),
            make_character(id='SBB_CHARACTER_PUMPKINKING', position=7, **EVIL),
        ], spells=[BEANS])
        enemy = make_player(characters=[make_character(attack=500, health=5000)])
        fight(player, enemy, limit=4, rng=random.Random(seed))
        if [char._level for char in player.graveyard] == [6, 3, 5, 6]:  # (whom the enemy attacks is random)
            break
    else:
        pytest.fail('they never died in that order')
    assert levels(player, 1, 2, 7) == [5, 2, 5]
    assert sorted(char._level for char in player.valid_characters()) == [2, 4, 5, 5]
