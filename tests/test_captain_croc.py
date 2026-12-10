"""
Captain Croc: "Last Breath: Summon the character I swallowed" (golden: "all the characters I've swallowed"). What it
swallowed is never logged, only what its Last Breath summons (played fight, 2026-12-10: a golden Wicked Witch of the
East), so the input has to say: `swallowed`, a list of character dicts.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.exceptions import SBBBSCrocException
from tests import make_character, make_player

CROC = 'SBB_CHARACTER_CAPTAINCROC'
WITCH = 'SBB_CHARACTER_WICKEDWITCHOFTHEWEST'
CAT = 'SBB_CHARACTER_CAT'


def croc(swallowed, golden=False):
    return make_character(id=CROC, attack=10, health=1, golden=golden, tribes=['evil', 'animal'], swallowed=swallowed)


def killer():
    return make_player(characters=[make_character(attack=50, health=100000)], treasures=["SBB_TREASURE_HERMES'BOOTS"])


def after_croc_dies(swallowed, golden=False):
    player = make_player(characters=[croc(swallowed, golden)])
    fight(player, killer(), limit=1)
    return sorted((char.id, char.attack, char.health) for char in player.characters.values() if char is not None)


def test_the_last_breath_summons_the_swallowed_character_with_its_stats():
    witch = make_character(id=WITCH, attack=208, health=52, golden=True)
    assert after_croc_dies([witch]) == [(WITCH, 208, 52)]


@pytest.mark.parametrize('golden, expected', [(False, 1), (True, 2)])
def test_a_golden_croc_summons_everything_it_swallowed(golden, expected):
    cats = [make_character(id=CAT, attack=3, health=3), make_character(id=CAT, attack=4, health=4)]
    assert len(after_croc_dies(cats, golden)) == expected


def test_a_croc_that_swallowed_nothing_summons_nothing():
    assert after_croc_dies([]) == []


def test_a_croc_whose_swallowed_card_is_unknown_cannot_be_simulated():
    with pytest.raises(SBBBSCrocException):
        make_player(characters=[make_character(id=CROC)])
