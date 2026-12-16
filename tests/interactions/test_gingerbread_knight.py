"""
Gingerbread Knight: "+7/+7 if you have 20 or less health" (golden +14/+14), its player's health as the fight starts
(Player.health, the hero's). A board in the log already shows the bonus; a Knight that arrives mid-fight gets it then.
A Knight that Wombats in Disguise summoned came out 26/19 and was 40/33 after Geppetto's +7/+7, his and its own (a
shared game's log, round 12).
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.characters import registry as character_registry
from tests import make_character, make_player

KNIGHT = 'SBB_CHARACTER_GINGERBREADKNIGHT'


def _arriving_knight(health, golden):
    player = make_player(raw=True, health=health, characters=[make_character(position=1)])
    knight = character_registry[KNIGHT].new(player, 2, golden=golden)
    player.summon(2, [knight])
    return knight


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('health, low', ((20, True), (1, True), (21, False), (40, False), (None, False)))
def test_a_knight_that_arrives_mid_fight_gets_its_bonus_if_its_player_has_20_or_less_health(health, low, golden):
    knight = _arriving_knight(health, golden)

    base = 14 if golden else 7
    bonus = (14 if golden else 7) if low else 0
    assert (knight.attack, knight.health) == (base + bonus, base + bonus)


def test_a_knight_on_the_starting_board_already_shows_its_bonus():
    player = make_player(raw=True, health=10, characters=[make_character(id=KNIGHT, position=1, attack=14, health=14)])
    enemy = make_player(raw=True, characters=[make_character(position=1, attack=0, health=1)])
    fight(player, enemy, limit=0)

    knight = player.characters[1]
    assert (knight.attack, knight.health) == (14, 14)


@pytest.mark.parametrize('siren_side_health, expected', ((10, (14, 14)), (30, (7, 7))))
def test_a_knight_copied_to_the_other_side_has_that_sides_bonus(siren_side_health, expected):
    # The Knight 14/14 is its own 7/7 plus +7/+7 (its player on 10 health); the Siren's copy keeps its own stats and
    # gets the bonus for its new player's health.
    player = make_player(raw=True, health=siren_side_health, treasures=["SBB_TREASURE_HERMES'BOOTS"], characters=[
        make_character(id='SBB_CHARACTER_LOBO', position=1, attack=100, health=100)])
    enemy = make_player(raw=True, health=10, characters=[make_character(id=KNIGHT, position=1, attack=14, health=14)])
    fight(player, enemy, limit=1)

    copy = next(char for char in player.valid_characters() if char.id == KNIGHT)
    assert (copy.attack, copy.health) == expected
