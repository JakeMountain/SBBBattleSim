"""
"After I attack" (Copycat) among the deaths of its attack (TO-044 in docs/combat-trigger-order.md): the attacker's own
death plays out first, with everything it sets off; then the ability; then everything the target's death sets off.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''
COPYCAT = 'SBB_CHARACTER_COPYCAT'
TIME_FLIES = 'SBB_CHARACTER_LEAPFROG'
BLACK_CAT = 'SBB_CHARACTER_BLACKCAT'
CAT = 'SBB_CHARACTER_CAT'
PIGS = 'SBB_CHARACTER_THREEBIGPIGS'
GOOD_BOY = 'SBB_CHARACTER_GOODBOY'
MUMMY = 'SBB_CHARACTER_WRETCHEDMUMMY'


def copycat(golden=False, **kwargs):
    return make_character(id=COPYCAT, position=1, golden=golden, tribes=['animal'], **kwargs)


def in_hand(id=TIME_FLIES):
    return make_character(id=id, attack=2, health=2, tribes=['animal'], own_stats=True)


def ids(player):
    return {slot: char.id for slot, char in player.characters.items() if char is not None}


@pytest.mark.parametrize('golden', [False, True])
@pytest.mark.parametrize('behind', [PIGS, BLACK_CAT])
@pytest.mark.parametrize('hero, card', [
    ('', TIME_FLIES),
    ('SBB_HERO_MORDRED', 'SBB_CHARACTER_PRINCESSPEEP'),
])
def test_what_comes_out_of_the_hand_takes_the_slot_before_a_dead_attackers_after_attack_summons(
        golden, behind, hero, card):
    # A full board: the attacker's slot is the only one free, and the card from the hand gets it.
    player = make_player(
        hero=hero or 'MISSING HERO',
        characters=[copycat(golden, attack=1, health=1)]
                   + [make_character(position=slot, health=100) for slot in (2, 3, 4, 6, 7)]
                   + [make_character(id=behind, position=5, health=100)],
        hand=[in_hand(card)], treasures=[BOOTS])
    fight(player, make_player(characters=[make_character(attack=50, health=1000)]), limit=1)

    assert ids(player)[1] == card
    assert player.hand == []


@pytest.mark.parametrize('dies', [True, False])
def test_the_after_attack_ability_sees_what_watching_for_the_attackers_death_did(dies):
    # Ring of Thunder's +1/+1 (to the characters behind the dead one) is on Good Boy when his Last Breath gives his stats away.
    player = make_player(
        characters=[copycat(attack=1, health=1 if dies else 100),
                    make_character(id=GOOD_BOY, position=5, attack=10, health=10, tribes=[Tribe.GOOD]),
                    make_character(position=7, attack=1, health=1, tribes=[Tribe.GOOD])],
        treasures=[BOOTS, 'SBB_TREASURE_RINGOFREVENGE'])
    fight(player, make_player(characters=[make_character(attack=50, health=1000)]), limit=1)

    given = player.characters[5].attack
    assert given == (11 if dies else 10)
    assert (player.characters[7].attack, player.characters[7].health) == (1 + given, 1 + given)


@pytest.mark.parametrize('attacker_dies', [True, False])
@pytest.mark.parametrize('target, hand, arrives', [
    (BLACK_CAT, [], CAT),  # the target's Last Breath
    ('', [TIME_FLIES], TIME_FLIES),  # what its death brings out of the hand
])
def test_the_after_attack_ability_comes_before_what_the_targets_death_sets_off(attacker_dies, target, hand, arrives):
    # The Wretched Mummy behind the attacker has no enemy to hit yet: what the target's death summons isn't there.
    player = make_player(
        characters=[copycat(attack=10, health=1 if attacker_dies else 100),
                    make_character(id=MUMMY, position=5, attack=50, health=100)],
        treasures=[BOOTS])
    enemy = make_player(characters=[make_character(id=target, attack=5, health=1, tribes=['animal'])],
                        hand=[in_hand(card) for card in hand])
    fight(player, enemy, limit=1)

    assert (1 in ids(player)) is not attacker_dies
    assert ids(enemy) == {1: arrives}


def test_when_both_die_the_ability_plays_between_the_two_deaths():
    # Slots 1 and 2 are free once the attacker (2) is gone: its Time Flies takes 2, then a Pig gets 1. The other
    # side's Cat only arrives after that, so the Mummy behind the attacker found nobody to hit.
    player = make_player(
        characters=[make_character(id=COPYCAT, position=2, attack=10, health=1, tribes=['animal'])]
                   + [make_character(position=slot, health=100) for slot in (3, 4, 7)]
                   + [make_character(id=PIGS, position=5, health=100),
                      make_character(id=MUMMY, position=6, attack=50, health=100)],
        hand=[in_hand()], treasures=[BOOTS])
    enemy = make_player(characters=[make_character(id=BLACK_CAT, attack=5, health=1, tribes=['animal'])])
    fight(player, enemy, limit=1)

    assert ids(player)[2] == TIME_FLIES
    assert ids(player)[1] == 'SBB_CHARACTER_PIGGY'
    assert ids(enemy) == {1: CAT}
