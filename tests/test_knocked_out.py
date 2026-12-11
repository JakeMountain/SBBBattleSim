"""A player knocked out of the game fights on as a ghost: its last board and its treasures, without its hero's
ability (TO-037 in the tracker's docs/combat-trigger-order.md).

Seen in a real fight (the tracker's replay corpus, 2026-12-10 fight 14): a ghost Celestial Tiger's Monster Manual gave
a dying Monster +2 Attack, not +4, and its Eye of Ares gave +5 Attack to both boards, not +10. The same player's
Celestial Tiger, still alive, doubled the same Monster Manual (fight 7 there: +4).
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason
from tests import make_character, make_player

TIGER = 'SBB_HERO_THECOLLECTOR'  # Celestial Tiger
MIMIC = 'SBB_TREASURE_TREASURECHEST'


def _times(tiger, knocked_out, mimic):
    """What a level 2 or 3 treasure is multiplied by: once, +1 for the Mimic, +1 for a living Celestial Tiger."""
    return 1 + int(mimic) + int(tiger and not knocked_out)


@pytest.mark.parametrize('mimic', (False, True))
@pytest.mark.parametrize('knocked_out', (False, True))
@pytest.mark.parametrize('tiger', (False, True))
def test_monster_manual_on_a_ghost_is_doubled_by_the_mimic_but_not_by_its_hero(tiger, knocked_out, mimic):
    player = make_player(
        characters=[make_character(attack=0, tribes=['monster'])],
        hero=TIGER if tiger else None,
        treasures=['SBB_TREASURE_MONSTERMANUAL'] + ([MIMIC] if mimic else []),
        knocked_out=knocked_out,
    )
    enemy = make_player(characters=[make_character(id='Enemy')])
    fight(player, enemy)

    monster = player.graveyard[0]
    assert monster.attack == 2 * _times(tiger, knocked_out, mimic)


@pytest.mark.parametrize('mimic', (False, True))
@pytest.mark.parametrize('knocked_out', (False, True))
@pytest.mark.parametrize('tiger', (False, True))
def test_eye_of_ares_on_a_ghost_gives_both_boards_what_its_treasures_alone_give(tiger, knocked_out, mimic):
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_BLACKCAT')],
        hero=TIGER if tiger else None,
        treasures=['SBB_TREASURE_EYESOFARES'] + ([MIMIC] if mimic else []),
        knocked_out=knocked_out,
    )
    enemy = make_player(characters=[make_character(id='SBB_CHARACTER_BLACKCAT')])
    fight(player, enemy, limit=1)

    for side in (player, enemy):
        assert side.characters[1].attack == 5 * _times(tiger, knocked_out, mimic) + 1


@pytest.mark.parametrize('knocked_out', (False, True))
def test_a_ghosts_hero_gives_no_aura(knocked_out):
    """Mihri, King Lion's aura (+1/+2 per stack to Royals) is off on a ghost, like Celestial Tiger's doubling.

    (A raw board's stats already hold its auras, so this reads the bonus the Royal was given, as test_mihri does.)
    """
    player = make_player(
        characters=[make_character(position=1, health=50), make_character(id='ROYAL', position=5, tribes=['royal'])],
        hero='SBB_HERO_KINGLION',
        mihri_buff=3,
        knocked_out=knocked_out,
    )
    enemy = make_player(characters=[make_character(id='SBB_CHARACTER_BLACKCAT')])
    fight(player, enemy, limit=1)

    given = [(action.attack, action.health) for action in player.characters[5]._action_history
             if action.reason == ActionReason.MIHRI_BUFF]
    assert given == ([] if knocked_out else [(3, 6)])


# Sad Dracula's "you attack first" on a ghost: tests/test_attack_first.py (GHOST_DRACULA).
