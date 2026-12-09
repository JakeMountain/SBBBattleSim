import pytest

from sbbbattlesim import fight
from tests import make_character, make_player


@pytest.mark.parametrize('treasures, casts', (
    ([], 1),
    (['SBB_TREASURE_ELDERWAND'], 2),
    (['SBB_TREASURE_ELDERWAND', 'SBB_TREASURE_TREASURECHEST'], 3),  # the Mimic doubles the extra cast (as played)
))
def test_wand_of_weirding_casts_starting_spells_twice(treasures, casts):
    # The opponent's Lightning Bolt hit two characters in a real fight: the Wand casts it twice
    player = make_player(raw=True, characters=[make_character(id='', attack=0, health=1)],
                         spells=['SBB_SPELL_LIGHTNINGBOLT'], treasures=treasures)
    enemy = make_player(raw=True, characters=[make_character(id='', attack=0, health=1000, position=5)])

    fight(player, enemy, limit=0)

    assert enemy.characters[5].health == 1000 - 10 * casts
