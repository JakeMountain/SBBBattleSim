import pytest

from sbbbattlesim import fight
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

# Baby Bear: Last Breath: Summon a 4/4 Papa Bear (that summons a 6/6 Mama Bear). Golden: 8/8 and 12/12, and neither
# bear is golden itself (test_golden_summons.py).
CHAIN = (
    ('Papa Bear', 4),
    ('Mama Bear', 6),
)


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('deaths', (1, 2))
def test_baby_bear_dies_into_papa_bear_who_dies_into_mama_bear(golden, deaths):
    player = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_BABYBEAR', position=6, attack=1, health=1, golden=golden)],
    )
    enemy = make_player(raw=True, characters=[make_character(attack=500, health=500)])
    fight(player, enemy, limit=deaths)

    name, stat = CHAIN[deaths - 1]
    bear = player.characters[6]
    assert bear.display_name == name
    assert not bear.golden
    assert (bear.attack, bear.health) == (stat * (2 if golden else 1),) * 2
    assert bear.tribes == {Tribe.GOOD, Tribe.ANIMAL}
