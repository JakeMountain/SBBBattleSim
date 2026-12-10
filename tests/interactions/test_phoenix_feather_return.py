import pytest

from sbbbattlesim import fight
from tests import make_character, make_player


@pytest.mark.parametrize('golden', (False, True))
def test_a_returned_character_keeps_its_stats_and_does_not_apply_its_summon_effect_again(golden):
    """
    Phoenix Feather brings the character back as it died, at full health; "when I'm summoned" effects (Shoulder
    Faeries' stats from the board) don't run again. Player.log 2026-12-09 fights 29 and 31: died 77/92, back 77/92.
    """
    player = make_player(
        raw=True,
        treasures=['SBB_TREASURE_PHOENIXFEATHER'],
        characters=[
            make_character(id='SBB_CHARACTER_GOODANDEVILSISTERS', position=1, attack=20, health=20, golden=golden),
            make_character(position=2, attack=3, health=3, tribes=['evil', 'good']),
        ],
    )
    enemy = make_player(raw=True, characters=[make_character(position=1, attack=25, health=1000)])
    fight(player, enemy, limit=1)

    faeries = player.characters[1]
    assert faeries is not None and faeries.id == 'SBB_CHARACTER_GOODANDEVILSISTERS'
    assert (faeries.attack, faeries.health) == (20, 20)
