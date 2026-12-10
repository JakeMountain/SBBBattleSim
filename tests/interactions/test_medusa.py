import pytest

from sbbbattlesim import fight
from tests import make_character, make_player

BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''


@pytest.mark.parametrize('golden', (True, False))
def test_medusa(golden):
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_MEDUSA', position=6, attack=1, health=1, golden=golden),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(attack=1, health=1)],
    )
    creature = enemy.characters[1]
    fight(player, enemy, limit=3)
    statue = enemy.characters[1]



    assert creature is not statue
    assert statue.health == (1 if golden else 4)


@pytest.mark.parametrize('defending_pos', (1, 2, 3, 4))
def test_medusa_attackslot(defending_pos):
    '''Test that dusa attacking the first unit doesnt break the attack order, and still allows the first attack slot to attack'''
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_MEDUSA', attack=1, health=5, position=6),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[
            make_character(attack=1, health=1, position=defending_pos),
            make_character(attack=10, health=1, position=5)
        ],
        treasures=[
            '''SBB_TREASURE_POWERGEM'''
        ]
    )
    fight(player, enemy, limit=2)



    dusa = player.characters[6]
    assert dusa
    assert dusa.health == 3


@pytest.mark.parametrize('attacking_pos', (1, 2, 3, 4))
def test_medusa_attackslot_2(attacking_pos):
    '''Test that if the first attack slot attacks and then dusa attacks it back, that the statue will not attack back again'''
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_MEDUSA', position=6, attack=1, health=5),
        ],
        treasures=[
        ]
    )
    enemy = make_player(
        characters=[
            make_character(attack=1, health=10, position=attacking_pos),
            make_character(attack=10, health=1, position=5)
        ],
        treasures=[
            '''SBB_TREASURE_POWERGEM''',
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    dusa = player.characters[6]

    fight(player, enemy, limit=3)



    assert dusa
    assert dusa.dead


def test_medusa_cupid():
    player = make_player(
        characters=[
            make_character(position=4, attack=1, health=1),
            make_character(id='SBB_CHARACTER_MEDUSA', position=6, attack=1, health=5),
        ]
    )
    enemy = make_player(
        characters=[make_character(id="SBB_CHARACTER_CUPID", attack=1, health=1)],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    creature = player.characters[4]
    fight(player, enemy, limit=1)
    statue = player.characters[4]



    assert creature is not statue
    assert statue.health == 5


@pytest.mark.parametrize('golden', (True, False))
def test_the_statue_belongs_to_the_defender_it_was_made_of(golden):
    """The Statue is the defender's: when it dies, its player despawns whatever stands in its slot, so it must not be
    the Medusa's player's. (A Court Wizard in the defender's slot: it was the Medusa's side that lost a character.)"""
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_MEDUSA', position=6, attack=1, health=5, golden=golden)],
        treasures=[BOOTS],
    )
    enemy = make_player(characters=[make_character(id='SBB_CHARACTER_COURTWIZARD', position=1, attack=1, health=9)])
    medusa = player.characters[6]
    fight(player, enemy, limit=1)

    statue = enemy.characters[1]
    assert statue.id in ('SBB_CHARACTER_STATUE', 'SBB_CHARACTER_GOLDENSTATUE')
    assert statue.player is enemy
    assert player.characters[6] is medusa and not medusa.dead
