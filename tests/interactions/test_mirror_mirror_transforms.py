"""
Mirror Mirror: "When one of your starting characters in your front row dies, summon a 1/1 plain copy of it."
A starting character that is transformed is still that starting character, so when it dies the copy is of what it was
turned into. In the game, starting characters that Medusa turned to stone each left a 1/1 Statue; the same for the
other transforms is a hypothesis (combat-trigger-order.md, section 4).
"""
import pytest

from sbbbattlesim import fight
from tests import make_character, make_player

BOOTS = "SBB_TREASURE_HERMES'BOOTS"  # its side attacks first
MIRROR = 'SBB_TREASURE_MIRRORUNIVERSE'
MIMIC = 'SBB_TREASURE_TREASURECHEST'
MEDUSA = 'SBB_CHARACTER_MEDUSA'
STATUE = 'SBB_CHARACTER_STATUE'
GOLDEN_STATUE = 'SBB_CHARACTER_GOLDENSTATUE'
PIG = 'SBB_CHARACTER_PIG'
GOOD_BOY = 'SBB_CHARACTER_GOODBOY'
FRONT, BACK = (1, 2, 3, 4), (5, 6, 7)


def _board(player):
    return {pos: (char.id, char.attack, char.health) for pos, char in player.characters.items() if char}


def _turned_to_stone(position, golden=False, treasures=(MIRROR,), **victim):
    """Medusa attacks a lone character in `position`, turns it into a Statue and kills it. Its player."""
    player = make_player(characters=[make_character(position=position, **victim)], treasures=list(treasures))
    enemy = make_player(characters=[make_character(id=MEDUSA, position=1, attack=20, health=20, golden=golden)],
                        treasures=[BOOTS])
    fight(player, enemy, limit=1)
    return player


@pytest.mark.parametrize('golden, statue', ((False, STATUE), (True, GOLDEN_STATUE)))
@pytest.mark.parametrize('position', FRONT)
def test_a_starting_front_row_character_turned_to_stone_leaves_a_plain_statue(position, golden, statue):
    assert _board(_turned_to_stone(position, golden, attack=30, health=30)) == {position: (statue, 1, 1)}


@pytest.mark.parametrize('position', BACK)
def test_a_back_row_character_turned_to_stone_leaves_nothing(position):
    assert _board(_turned_to_stone(position)) == {}


def test_without_mirror_mirror_a_statue_leaves_nothing():
    assert _board(_turned_to_stone(1, treasures=())) == {}


def test_mimic_doubles_the_statues_too():
    assert _board(_turned_to_stone(1, treasures=(MIRROR, MIMIC))) == {1: (STATUE, 1, 1), 2: (STATUE, 1, 1)}


def test_a_character_turned_to_stone_loses_its_own_last_breath():
    """Only what watches the starting character stays with it, not its abilities."""
    player = make_player(characters=[make_character(id=GOOD_BOY, position=1, attack=9, health=9, tribes=['good']),
                                     make_character(position=5, attack=2, health=3, tribes=['good'])],
                         treasures=[MIRROR])
    enemy = make_player(characters=[make_character(id=MEDUSA, position=1, attack=20, health=20)], treasures=[BOOTS])
    fight(player, enemy, limit=1)
    board = _board(player)
    assert board[1] == (STATUE, 1, 1)
    assert board[5][1:] == (2, 3)


def test_the_copy_is_not_a_starting_character_turned_to_stone_or_not():
    """One copy per starting character: the copy of the Statue leaves nothing, whatever kills it."""
    player = _fight_on_from_a_statue()
    assert _board(player) == {}


def _fight_on_from_a_statue():
    player = make_player(characters=[make_character(position=1)], treasures=[MIRROR])
    enemy = make_player(characters=[make_character(id=MEDUSA, position=pos, attack=20, health=20)
                                    for pos in (1, 2)], treasures=[BOOTS])
    fight(player, enemy)
    return player


def test_a_starting_character_turned_into_a_pig_leaves_a_pig():
    player = make_player(characters=[make_character(position=1, attack=30, health=30)], treasures=[MIRROR])
    enemy = make_player(characters=[make_character(position=1, attack=50, health=50)],
                        spells=['SBB_SPELL_PIGOMORPH'], treasures=[BOOTS])
    fight(player, enemy, limit=1)
    assert _board(player) == {1: (PIG, 1, 1)}


@pytest.mark.parametrize('golden', (False, True))
def test_a_starting_polywoggle_leaves_a_plain_copy_of_what_it_became(golden):
    became = []

    def watch(kind, **details):
        if kind == 'transform':
            became.append(details['new'].id)

    class First:
        """Always the first choice, so the fight is the same every time."""
        choice = staticmethod(lambda seq: seq[0])
        sample = staticmethod(lambda population, k, **kwargs: list(population)[:k])

    player = make_player(level=3, treasures=[BOOTS, MIRROR],
                         characters=[make_character(id='SBB_CHARACTER_POLYWOGGLE', position=1, attack=5, health=5,
                                                    golden=golden)])
    enemy = make_player(characters=[make_character(position=1), make_character(position=2, attack=500, health=500)])
    fight(player, enemy, limit=2, rng=First(), observer=watch)
    assert len(became) == 1
    copy = player.characters[1]
    assert (copy.id, copy.golden) == (became[0], False)
    assert (copy.attack, copy.health) == (1, 1)
