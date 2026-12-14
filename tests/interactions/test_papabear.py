import pytest

from sbbbattlesim import fight
from tests import make_character, make_player


@pytest.mark.parametrize('golden,stat', ((False, 6), (True, 12)))
def test_papabear_summons_mama_bear_with_card_stats(golden, stat):
    """Papa Bear: Last Breath: Summon a 6/6 Mama Bear (12/12 when golden)."""
    player = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_PAPABEAR', position=6,
                                   attack=1, health=1, golden=golden)],
    )
    enemy = make_player(raw=True, characters=[make_character(attack=500, health=500)])
    fight(player, enemy, limit=1)

    mama = player.characters[6]
    assert mama.display_name == 'Mama Bear'
    assert not mama.golden  # (golden: the card data's Regular 12/12 Mama Bear)
    assert (mama.attack, mama.health) == (stat, stat)
