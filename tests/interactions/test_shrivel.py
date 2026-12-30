"""
Shrivel's -12/-12 lowers max Health (SBB_SPELL_ENFEEBLEMENT), so whatever reads "my Health" afterwards reads the lowered
one, and a character that comes back with none left has 1.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason, Damage
from sbbbattlesim.characters import registry
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

SHRIVEL = 'SBB_SPELL_ENFEEBLEMENT'


def shrivelled(card, attack, health, golden=False, treasures=()):
    """`card` alone on its board, hit by the enemy's Shrivel."""
    player = make_player(raw=True, treasures=list(treasures),
                         characters=[make_character(id=card, attack=attack, health=health, golden=golden)])
    enemy = make_player(raw=True, spells=[SHRIVEL])
    fight(player, enemy, limit=0)
    return player, player.characters[1]


def kill(char):
    Damage(reason=ActionReason.DAMAGE_WHILE_ATTACKING, source=char, targets=[char], damage=999).resolve()


@pytest.mark.parametrize('golden, gain', ((False, (5, 11)), (True, (10, 22))), ids=('good_boy', 'golden_good_boy'))
def test_a_last_breath_giving_my_stats_gives_the_shrivelled_ones(golden, gain):
    """The developers' example: a golden Good Boy 17/23 Shrivelled to 5/11 gives +10/+22."""
    player, good_boy = shrivelled('SBB_CHARACTER_GOODBOY', 17, 23, golden=golden)
    assert (good_boy.attack, good_boy.health) == (5, 11)
    friend = registry[''].new(player, 5, False, attack=1, health=1, tribes={Tribe.GOOD})
    player.summon(5, [friend])

    kill(good_boy)

    assert (friend.attack, friend.health) == (1 + gain[0], 1 + gain[1])


def test_a_phoenix_feather_returns_a_character_shrivelled_to_no_health_with_one():
    player, char = shrivelled('', 20, 30, treasures=['SBB_TREASURE_PHOENIXFEATHER'])
    char._damage = char.health - 1  # (hurt, then hit once more: it died at 8 Attack and 18 max Health)
    kill(char)
    assert (player.characters[1].attack, player.characters[1].health) == (8, 18)

    player, char = shrivelled('', 20, 10, treasures=['SBB_TREASURE_PHOENIXFEATHER'])
    assert player.characters[1] is char and not char.dead
    assert (char.attack, char.health) == (8, 1)


def test_a_fight_from_before_the_fix_takes_the_health_as_damage():
    player = make_player(raw=True, old_rules=['shrivel-is-damage'],
                         characters=[make_character(id='', attack=20, health=30)])
    fight(player, make_player(raw=True, old_rules=['shrivel-is-damage'], spells=[SHRIVEL]), limit=0)
    char = player.characters[1]
    assert (char.attack, char.health, char.max_health) == (8, 18, 30)
