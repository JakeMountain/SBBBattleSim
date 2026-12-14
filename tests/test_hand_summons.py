"""
Summoning from the hand: Time Flies ("when one of your characters dies, summon me from your hand"), Mordred ("the
first time one of your characters dies each brawl, summon the leftmost character from your hand"), and where those
summons fall among a death's Last Breaths (TO-022 in docs/combat-trigger-order.md).
"""
import random

import pytest

from sbbbattlesim import fight
from sbbbattlesim.simulate import from_state
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player
from tests.test_simulate import MockLogObject

TIME_FLIES = 'SBB_CHARACTER_LEAPFROG'
CAT = 'SBB_CHARACTER_CAT'
BLACK_CAT = 'SBB_CHARACTER_BLACKCAT'
GOOD_BOY = 'SBB_CHARACTER_GOODBOY'
BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''


def time_flies(position=1):
    return make_character(id=TIME_FLIES, attack=2, health=2, tribes=['animal'], position=position)


def board(player):
    return {slot: char for slot, char in player.characters.items() if char is not None}


def hits_hard_and_first(attack=50):
    return make_player(characters=[make_character(attack=attack, health=100000)], treasures=[BOOTS])


# -- Time Flies and the Last Breaths of the death that brought it out ---------------------------------------------

@pytest.mark.parametrize('crown, expected', [
    # Time Flies is Animal only. Crown of Atlas ("Your Animals have +1/+1 and are Good") makes it Good as it arrives,
    # so Good Boy's Last Breath ("Give your other Good characters my Attack and Health"), which plays after it
    # arrives, reaches it: 2/2 + 1/1 from the Crown + Good Boy's 5/1. (Played fight, 2026-12-09.)
    (True, (8, 4)),
    (False, (2, 2)),  # not Good: the Last Breath doesn't reach it
])
def test_good_boy_buffs_the_time_flies_its_death_brought_out(crown, expected):
    player = make_player(
        characters=[make_character(id=GOOD_BOY, attack=5, health=1, tribes=['good', 'animal'])],
        hand=[time_flies()],
        treasures=['SBB_TREASURE_CROWNOFATLAS'] if crown else [],
    )
    fight(player, hits_hard_and_first(), limit=1)

    arrived = board(player)[1]
    assert arrived.id == TIME_FLIES
    assert (arrived.attack, arrived.health) == expected
    assert Tribe.GOOD in arrived.tribes if crown else Tribe.GOOD not in arrived.tribes


def test_a_last_breath_summon_takes_the_slot_before_time_flies_comes_out():
    # (TO-022: a Black Cat's Cat takes the dead character's slot, and Time Flies arrives in the next one.)
    player = make_player(
        characters=[make_character(id=BLACK_CAT, attack=1, health=1, tribes=['animal'])],
        hand=[time_flies()],
    )
    fight(player, hits_hard_and_first(), limit=1)

    assert {slot: char.id for slot, char in board(player).items()} == {1: CAT, 2: TIME_FLIES}


@pytest.mark.parametrize('golden, mummy_attack, expected_time_flies_health', [
    (False, 1, 1),     # 1 damage: the Time Flies (2/2) is hit and lives
    (False, 2, None),  # 2 damage: it dies
    (True, 1, None),   # golden: double the Attack, 2 damage
])
def test_the_other_sides_last_breath_can_reach_a_time_flies_that_came_out_with_it(golden, mummy_attack,
                                                                                    expected_time_flies_health):
    # TO-022: the hand summon comes before every Last Breath that doesn't summon, on both sides. A character trades
    # with a Wretched Mummy ("Last Breath: deal damage equal to my Attack to a random enemy"); its death brings out a
    # Time Flies, which is then the Mummy's only enemy. (Played fight: the Mummy hit the Time Flies, game.log
    # 2026-12-14 fight 8.)
    time_flies_player = make_player(
        characters=[make_character(attack=10, health=1)], hand=[time_flies()], treasures=[BOOTS])
    mummy_player = make_player(characters=[make_character(
        id='SBB_CHARACTER_WRETCHEDMUMMY', attack=mummy_attack, health=1, golden=golden, tribes=['evil', 'monster'])])
    fight(time_flies_player, mummy_player, limit=1)

    arrived = [char for char in board(time_flies_player).values() if char.id == TIME_FLIES]
    if expected_time_flies_health is None:
        assert arrived == [] and time_flies_player.hand == []
        assert any(char.id == TIME_FLIES for char in time_flies_player.graveyard)
    else:
        assert [(char.attack, char.health) for char in arrived] == [(2, expected_time_flies_health)]


def test_every_last_breath_that_summons_says_so():
    # die_together orders a death step by it (TO-022): summoning Last Breaths, then hand summons, then the rest.
    import inspect
    import re
    from sbbbattlesim import characters, heroes, spells, treasures  # noqa: F401 (load every card module)
    from sbbbattlesim.events import OnDeath

    def subclasses(cls):
        for sub in cls.__subclasses__():
            yield sub
            yield from subclasses(sub)

    calls_summon = re.compile(r'\.summon(_random|_from_different_locations)?\(')
    wrong = sorted(event.__module__ + '.' + event.__name__ for event in set(subclasses(OnDeath))
                   if event.__module__.startswith('sbbbattlesim.') and event.last_breath
                   and bool(calls_summon.search(inspect.getsource(event))) != event.summons)
    assert wrong == []


def test_good_boys_buff_does_not_reach_a_time_flies_that_stays_in_the_hand_with_no_death_to_bring_it():
    # No death of Good Boy's own side before the attack: Time Flies has not come out, so nothing for the buff to reach.
    player = make_player(
        characters=[make_character(id=GOOD_BOY, attack=5, health=100, tribes=['good', 'animal'])],
        hand=[time_flies()],
        treasures=['SBB_TREASURE_CROWNOFATLAS'],
    )
    fight(player, hits_hard_and_first(attack=1), limit=1)

    assert [char.id for char in player.hand] == [TIME_FLIES]
    assert [char.id for char in board(player).values()] == [GOOD_BOY]


# -- The hand's own effects follow the hand ----------------------------------------------------------------------

def dying_black_cat_player(**kwargs):
    return make_player(characters=[make_character(id=BLACK_CAT, attack=1, health=1, tribes=['animal'])], **kwargs)


def test_a_card_that_enters_the_hand_later_acts_from_it():
    player = dying_black_cat_player()
    player.add_character_to_hand(time_flies())
    fight(player, hits_hard_and_first(), limit=1)

    assert sorted(char.id for char in board(player).values()) == [CAT, TIME_FLIES]
    assert player.hand == []


def test_a_card_that_leaves_the_hand_stops_acting_from_it():
    player = dying_black_cat_player(hand=[time_flies()])
    player.remove_from_hand(player.hand[0])
    fight(player, hits_hard_and_first(), limit=1)

    assert [char.id for char in board(player).values()] == [CAT]


def test_each_time_flies_in_the_hand_answers_one_death():
    player = make_player(
        characters=[make_character(id=CAT, position=slot, attack=1, health=1, tribes=['animal']) for slot in (1, 2)],
        hand=[time_flies(position=3), time_flies(position=4)],
    )
    fight(player, hits_hard_and_first(), limit=1)

    # one death so far: one Time Flies came out, the other waits for the next
    assert [char.id for char in player.hand] == [TIME_FLIES]
    assert sum(char.id == TIME_FLIES for char in board(player).values()) == 1


# -- Mordred ----------------------------------------------------------------------------------------------------

def mordred_player(characters, hand):
    return make_player(hero='SBB_HERO_MORDRED', characters=characters, hand=hand)


def hand_card(attack, position):
    return make_character(id=CAT, attack=attack, health=1000, position=position)


def on_board(player, attack):
    return [char for char in board(player).values() if char.id == CAT and char.attack == attack]


def in_hand(player, attack):
    return [char for char in player.hand if char.attack == attack]


@pytest.mark.parametrize('time_flies_in_hand', (False, True))
def test_mordred_summons_the_leftmost_hand_card_on_the_first_death_only(time_flies_in_hand):
    hand = [hand_card(attack=4, position=2), hand_card(attack=3, position=1)]
    if time_flies_in_hand:
        hand.append(time_flies(position=5))
    for seed in range(3):
        player = mordred_player(
            [make_character(id=CAT, position=slot, attack=1, health=1) for slot in (1, 2, 3)], hand)
        fight(player, hits_hard_and_first(attack=5), limit=40, rng=random.Random(seed))

        # all three Cats died; the leftmost card came out for the first death, and the next death left the other one
        assert on_board(player, attack=3), seed
        assert in_hand(player, attack=4), seed
        assert not on_board(player, attack=4), seed


@pytest.mark.parametrize('time_flies_in_hand', (False, True))
def test_mordred_with_no_room_keeps_the_card_in_the_hand_and_uses_up_the_first_death(time_flies_in_hand):
    # Seven Black Cats: whichever dies leaves a Cat in its slot, so the board is full when Mordred comes to summon.
    hand = [hand_card(attack=3, position=1)]
    if time_flies_in_hand:
        hand.append(time_flies(position=5))
    for seed in range(3):
        player = mordred_player(
            [make_character(id=BLACK_CAT, position=slot, attack=1, health=1, tribes=['animal']) for slot in range(1, 8)],
            hand)
        fight(player, hits_hard_and_first(attack=5), limit=30, rng=random.Random(seed))

        # Later deaths freed slots (so the board isn't full), and the card still never came out
        assert len(board(player)) < 7, seed
        assert in_hand(player, attack=3), seed


def test_mordreds_first_death_is_used_up_even_with_an_empty_hand():
    player = mordred_player([make_character(id=CAT, position=slot, attack=1, health=1) for slot in (1, 2)], [])
    fight(player, hits_hard_and_first(attack=5), limit=1)
    assert len(board(player)) == 1

    player.add_character_to_hand(make_character(id=CAT, attack=3, health=1000))
    player.despawn(board(player)[min(board(player))])  # the second death

    assert len(player.hand) == 1 and not board(player)


# -- Facts about the log's cards -------------------------------------------------------------------------------

@pytest.mark.parametrize('subtypes, expected', [
    (None, ['animal']),  # the log gave none (a card in the hand has none to give): the card's own tribes
    (['good', 'animal'], ['good', 'animal']),
    ([], []),  # a card the log shows with no tribe has none
])
def test_a_card_whose_log_gives_no_subtypes_has_its_own_tribes(subtypes, expected):
    state = {'Me': [MockLogObject(zone='Hand', content_id=TIME_FLIES, cardattack='2', cardhealth='2',
                                  is_golden=False, cost='4', slot='0', subtypes=subtypes)]}
    assert sorted(from_state(state)['Me']['hand'][0]['tribes']) == sorted(expected)


# -- What a Time Flies from the hand arrives as ---------------------------------------------------------------------

def test_bearstine_doubles_what_the_board_lends_a_time_flies_that_arrives_from_the_hand():
    # Played fight 2026-12-10 #28: a golden Time Flies (4/4 in the hand) came out 18/12: Three of Swords' +3 attack and
    # Bearstine's +2/+2 are on it as it arrives, and Bearstine ("When you summon an Animal during a brawl, double its
    # Attack and Health") doubles that: (4+3+2) x 2 / (4+2) x 2. It is the first card in the hand that comes out.
    golden = make_character(id=TIME_FLIES, attack=4, health=4, golden=True, tribes=['animal'], position=0)
    plain = make_character(id=TIME_FLIES, attack=2, health=2, tribes=['animal'], position=1)
    player = make_player(
        characters=[make_character(id=BLACK_CAT, attack=1, health=1, tribes=['animal'], position=1),
                    make_character(id='SBB_CHARACTER_PROSPERO', attack=7, health=100000, position=5,
                                   tribes=['animal', 'good', 'mage'])],
        hand=[golden, plain],
        treasures=['SBB_TREASURE_SURGINGSTONE'],
    )
    fight(player, hits_hard_and_first(), limit=1)

    arrived = [char for char in board(player).values() if char.id == TIME_FLIES]
    assert [(char.attack, char.health) for char in arrived] == [(18, 12)]
