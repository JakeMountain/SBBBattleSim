import pytest

from sbbbattlesim import fight
from tests import make_character, make_player

MIMIC = 'SBB_TREASURE_TREASURECHEST'
COLLECTOR = 'SBB_HERO_THECOLLECTOR'  # doubles treasures of level 3 or less


# Mimic doubles every treasure; the Collector doubles those of level 3 or less. A treasure does its effect once, plus
# once per doubling. HYPOTHESIS: the doublings add up (Mimic and Collector on a level 3 treasure: 3 times, not 2);
# no log has had both, the sim's own model says so.
@pytest.mark.parametrize('hero, with_mimic', (
    (None, False), (None, True), (COLLECTOR, False), (COLLECTOR, True),
))
@pytest.mark.parametrize('treasure, level, attack_per_use', (
    ('SBB_TREASURE_CURSEDTHRONE', 2, 1),  # Royals: Slay: +1/+1
    ('SBB_TREASURE_SPEAROFACHILLES', 4, 7),  # +7/+7 before each attack
))
def test_a_doubled_treasure_does_its_effect_once_per_doubling(hero, with_mimic, treasure, level, attack_per_use):
    times = 1 + with_mimic + bool(hero and level <= 3)
    player = make_player(
        raw=True, hero=hero,
        characters=[make_character(attack=5, health=50, tribes=['royal'])],
        treasures=[treasure, MIMIC if with_mimic else None],
    )
    enemy = make_player(raw=True, characters=[make_character(attack=0, health=1)])

    fight(player, enemy)

    assert player.characters[1].attack == 5 + attack_per_use * times
