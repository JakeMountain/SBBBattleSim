"""
Captain Croc: "Last Breath: Summon the character I swallowed" (golden: "all the characters I've swallowed"). Croc Bait
swallows a character of its player's board and turns it into a 10/10 Croc. What a Croc holds isn't on the board, so it
comes in the input as `swallowed`; the tracker follows it from the cast (see CaptainCrocLastBreath and TO-034).
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.exceptions import SBBBSCrocException
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

CROC = 'SBB_CHARACTER_CAPTAINCROC'
BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''
WITCH = 'SBB_CHARACTER_WICKEDWITCHOFTHEWEST'
CAT = 'SBB_CHARACTER_CAT'
FILLER = 'SBB_CHARACTER_BABYROOT'


def swallowed(id=WITCH, attack=208, health=52, golden=True, tribes=('evil', 'mage')):
    return make_character(id=id, attack=attack, health=health, golden=golden, tribes=list(tribes), cost=3)


def croc(contents, golden=False, position=1, **kwargs):
    stats = 20 if golden else 10
    return make_character(id=CROC, attack=stats, health=stats, golden=golden, tribes=['evil', 'animal'],
                          position=position, swallowed=contents, **kwargs)


def side(*characters, treasures=()):
    """A side whose first character (the Croc, in these tests) attacks first."""
    return make_player(characters=list(characters), treasures=[BOOTS, *treasures])


def wall():
    """What the Croc attacks: it dies to the hit back."""
    return make_player(characters=[make_character(attack=1000, health=100000)])


def board(player):
    return {slot: char for slot, char in player.characters.items() if char is not None}


def test_a_croc_summons_what_it_swallowed_into_its_slot_with_its_stats():
    # The played fight (2026-12-09, round 17): a Croc holding a golden 208/52 Wicked Witch of the East (the card's
    # id says WEST) died, and the Witch came out 208/52 in the Croc's slot.
    player = side(croc([swallowed()], position=4))
    fight(player, wall(), limit=1)

    arrived = board(player)[4]
    assert (arrived.id, arrived.attack, arrived.health, arrived.golden) == (WITCH, 208, 52, True)


@pytest.mark.parametrize('golden, expected', [
    # A golden Croc (three combined) summons all it holds, the first into its own slot and the rest in the spawn
    # order from there (TO-021: from slot 2, 2 3 4 1 ...).
    (True, {2: 'first', 3: 'second', 4: 'third'}),
    # A Croc summons only "the character I swallowed": it holds one.
    (False, {2: 'first'}),
])
def test_a_golden_croc_summons_everything_it_swallowed_in_order(golden, expected):
    contents = [swallowed(id=CAT, attack=n, health=n, golden=False, tribes=['animal']) for n in (1, 2, 3)]
    player = side(croc(contents, golden=golden, position=2))
    fight(player, wall(), limit=1)

    names = {1: 'first', 2: 'second', 3: 'third'}
    assert {slot: names[char.attack] for slot, char in board(player).items()} == expected


def test_what_comes_out_of_a_croc_gets_the_sides_auras_like_any_summon():
    # Crown of Atlas: "Your Animals have +1/+1 and are Good". The swallowed stats are the character's own; the side
    # lends its aura when it arrives, as it does to a Black Cat's Cat.
    player = side(croc([swallowed(id=CAT, attack=3, health=3, golden=False, tribes=['animal'])]),
                  treasures=['SBB_TREASURE_CROWNOFATLAS'])
    fight(player, wall(), limit=1)

    arrived = board(player)[1]
    assert (arrived.attack, arrived.health) == (4, 4)
    assert Tribe.GOOD in arrived.tribes


def test_a_golden_croc_on_a_full_board_summons_only_what_fits():
    # The Croc's own slot is free once it is gone, so the first one always comes out; the rest need room.
    contents = [swallowed(id=CAT, attack=n, health=n, golden=False, tribes=['animal']) for n in (1, 2, 3)]
    player = side(croc(contents, golden=True, position=1),
                  *[make_character(id=FILLER, attack=0, health=100, position=slot) for slot in range(2, 8)])
    fight(player, wall(), limit=1)

    assert (board(player)[1].id, board(player)[1].attack) == (CAT, 1)
    assert [char.id for char in board(player).values()].count(CAT) == 1


def test_a_croc_that_swallowed_nothing_summons_nothing():
    player = side(croc([], position=1))
    fight(player, wall(), limit=1)
    assert board(player) == {}


def test_a_croc_whose_contents_are_unknown_cannot_be_simulated():
    with pytest.raises(SBBBSCrocException):
        make_player(characters=[croc(None)])


def test_a_croc_made_by_a_card_rather_than_croc_bait_holds_nothing():
    from sbbbattlesim.characters import registry
    player = make_player()
    new = registry[CROC].new(player=player, position=1, golden=False)
    assert new.swallowed == []


def test_a_copy_of_a_croc_holds_what_the_croc_holds():
    # (Reduplicator, and Phoenix Feather's extra copies with a Mimic. Hypothesis: no log has had one yet.)
    from sbbbattlesim.characters import registry
    player = make_player()
    original = registry[CROC](player=player, **croc([swallowed()]))
    assert original.copy().swallowed == original.swallowed
