"""
Whose turn it is to attack (TO-036). Each side keeps the slot of its last attacker. If that character is still there
(it survived, or was transformed), the turn moves on to the next slot that holds a character with Attack. If it isn't
(it died), the search starts at that slot, so a character that arrived in it since attacks next: a Last Breath's
token, what a Captain Croc swallowed, a Phoenix Feather's return. That holds however many times in a row it happens.

Evidence: 105 cases in the logs where a character arrived in a dead attacker's slot before its side's next turn, and
it attacked every time (Sphinx game, 2026-12-10 fight 12: a Captain Croc, then a Three Big Pigs, then a Big Pig, all
from slot 6); 2 where the last attacker had been transformed (Polywoggle), and the turn moved on.
"""
import pytest

from sbbbattlesim import fight
from tests import make_character, make_player

BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''
PHOENIX = 'SBB_TREASURE_PHOENIXFEATHER'
CROC = 'SBB_CHARACTER_CAPTAINCROC'
CAT = 'SBB_CHARACTER_CAT'
BLACK_CAT = 'SBB_CHARACTER_BLACKCAT'
THREE_BIG_PIGS = 'SBB_CHARACTER_THREEBIGPIGS'
BIG_PIG = 'SBB_CHARACTER_PIGGY'
POLYWOGGLE = 'SBB_CHARACTER_POLYWOGGLE'
PLAIN = ''  # (a character with no abilities)


def croc(contents, position=5):
    return make_character(id=CROC, attack=10, health=10, tribes=['evil', 'animal'], position=position,
                          swallowed=[contents])


def crocs(depth, innermost, position=5):
    """A Croc holding a Croc holding ... (`depth` Crocs) holding `innermost`."""
    held = innermost
    for _ in range(depth):
        held = croc(held, position=position)
    return held


def walls():
    """Front-row characters that never attack and take the enemy's hits, so only the back row's attacks matter."""
    return [make_character(attack=0, health=100000, position=slot) for slot in (1, 2, 3, 4)]


def killer():
    """The enemy: kills whatever attacks it."""
    return make_player(characters=[make_character(attack=1000, health=1000000)])


def attacks_of(player, enemy, limit):
    """(slot, card id) of each of `player`'s attacks, in order."""
    seen = []

    def observer(kind, **details):
        if kind == 'attack' and details['attacker'].player is player:
            seen.append((details['attacker'].position, details['attacker'].id))

    fight(player, enemy, limit=limit, observer=observer)
    return seen


@pytest.mark.parametrize('depth', [1, 3, 5, 6, 8])
def test_each_character_that_arrives_in_a_dead_attackers_slot_attacks_next(depth):
    # A Croc holding a Croc ... holding a Cat, in slot 5: each dies attacking and the next comes out in slot 5. Each
    # attacks in turn, however long the chain (the simulator used to give the turn away after five), and only then
    # does the turn reach slot 6.
    player = make_player(characters=[*walls(), crocs(depth, make_character(id=CAT, attack=1, health=1, position=5)),
                                     make_character(attack=1, health=100000, position=6)],
                         treasures=[BOOTS])
    seen = attacks_of(player, killer(), limit=2 * (depth + 2))
    assert seen == [(5, CROC)] * depth + [(5, CAT), (6, PLAIN)]


@pytest.mark.parametrize('arrival, comes_out, treasures', [
    (make_character(id=BLACK_CAT, attack=1, health=1, position=6), CAT, []),  # a Last Breath's token
    (make_character(id=BLACK_CAT, attack=2, health=2, golden=True, position=6), CAT, []),
    (make_character(id=THREE_BIG_PIGS, attack=9, health=9, position=6), BIG_PIG, []),  # one of several summons
    (croc(make_character(id=CAT, attack=1, health=1, position=6), position=6), CAT, []),  # what a Croc swallowed
    (make_character(attack=50, health=1, position=6), PLAIN, [PHOENIX]),  # the same character, returned
])
def test_whatever_put_a_character_in_the_dead_attackers_slot_it_attacks_next(arrival, comes_out, treasures):
    # Slot 5 first: four Crocs and a plain character, five attackers that die in a row from the same slot. Then the
    # character in slot 6 attacks and dies, and what took its slot attacks next, before slot 7.
    player = make_player(characters=[*walls(), crocs(4, make_character(attack=1, health=1, position=5)), arrival,
                                     make_character(attack=1, health=100000, position=7)],
                         treasures=[BOOTS, *treasures])
    seen = attacks_of(player, killer(), limit=2 * 8)
    assert seen[:7] == [(5, CROC)] * 4 + [(5, PLAIN), (6, arrival['id']), (6, comes_out)]
    assert (7, PLAIN) in seen[7:]


def test_a_character_that_survives_its_attack_passes_the_turn_to_the_next_slot():
    player = make_player(characters=[make_character(attack=1, health=100000, position=slot) for slot in (2, 5, 7)],
                         treasures=[BOOTS])
    enemy = make_player(characters=[make_character(attack=0, health=100000)])
    assert [slot for slot, _ in attacks_of(player, enemy, limit=12)] == [2, 5, 7, 2, 5, 7]


def test_a_character_transformed_after_its_attack_counts_as_the_one_that_attacked():
    # Polywoggle's Slay turns it into another character in its slot. That character doesn't attack next: the turn
    # moves on (2026-12-09-b fights 3 and 25).
    player = make_player(characters=[make_character(id=POLYWOGGLE, attack=1, health=100, position=1),
                                     make_character(attack=1, health=100000, position=2)],
                         treasures=[BOOTS], level=2)
    enemy = make_player(characters=[make_character(attack=0, health=1, position=slot) for slot in (1, 2, 3)]
                        + [make_character(attack=0, health=100000, position=5)])
    seen = attacks_of(player, enemy, limit=4)
    assert seen[0] == (1, POLYWOGGLE)
    assert player.characters[1].id != POLYWOGGLE  # (it slew, and was transformed)
    assert seen[1] == (2, PLAIN)
