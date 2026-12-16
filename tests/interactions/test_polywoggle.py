import pytest

from sbbbattlesim import fight
from tests import make_character, make_player


@pytest.mark.parametrize('golden', (True, False))
@pytest.mark.parametrize('level', (2, 3, 4, 5, 6))
def test_polywoggle(golden, level):
    player = make_player(
        level=level,
        characters=[
            make_character(id='SBB_CHARACTER_POLYWOGGLE', position=2, attack=2, health=2, golden=golden),
            make_character(id='SBB_CHARACTER_NIGHTSTALKER', position=5, attack=1, health=1),
            make_character(id='SBB_CHARACTER_BABAYAGA', position=6, attack=3, health=6, golden=golden),

        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[
            make_character(attack=0, health=1, position=1),
            make_character(attack=0, health=1, position=2),
        ],
    )
    woggle = player.characters[5]
    fight(player, enemy, limit=3)


    # "one level higher than your hero"; golden, an Upgraded (golden) character of that same level

    assert (player.characters[5].attack, player.characters[5].health) == (2, 2), 'Vainpire probably didnt attack'
    assert player.characters[2] is not None
    assert player.characters[2] is not woggle, 'Its still the polywoggle unfortunately'
    assert player.characters[2].golden == golden
    assert player.characters[2].cost == min(6, level + 1)


@pytest.mark.parametrize('golden', (True, False))
def test_polywoggle_becomes_the_new_card_with_its_own_stats_doubled_if_golden_plus_what_it_gained(golden):
    # A golden Polywoggle with 12/8 of its own became a 16/18 golden Baba Yaga: 6/12 + 10/6 (2026-12-09-b fight 25).
    from sbbbattlesim.characters import registry as character_registry
    player = make_player(level=4, characters=[
        make_character(id='SBB_CHARACTER_POLYWOGGLE', position=1, attack=12, health=8, golden=golden)],
        treasures=["SBB_TREASURE_HERMES'BOOTS"])
    enemy = make_player(characters=[make_character(attack=0, health=1, position=1)])
    fight(player, enemy, limit=1)

    new = player.characters[1]
    card = character_registry[new.id]
    multiplier = 2 if golden else 1
    assert new.golden == golden and card._level == 5
    assert (new.attack, new.health) == (card._attack * multiplier + 12 - multiplier,
                                        card._health * multiplier + 8 - multiplier)
