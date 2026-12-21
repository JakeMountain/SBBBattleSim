"""
Summoning from the hand: Time Flies ("when one of your characters dies, summon me from your hand"), Mordred ("the
first time one of your characters dies each brawl, summon the leftmost character from your hand"), and where those
summons fall among a death's Last Breaths (TO-022 in docs/combat-trigger-order.md; how many come out, TO-042).
"""
import random

import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import die_together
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
    # (own_stats: a card as it is by itself, not as the game shows it in the hand with its board's auras on it)
    return make_character(id=TIME_FLIES, attack=2, health=2, tribes=['animal'], position=position, own_stats=True)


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


# -- How many Time Flies one death brings out ---------------------------------------------------------------------

def numbered_time_flies(count, golden=()):
    """Time Flies told apart by their Health (101, 102, ... in the order of the hand)."""
    return [make_character(id=TIME_FLIES, attack=1, health=100 + n, golden=n in golden, tribes=['animal'], position=n,
                           own_stats=True) for n in range(1, count + 1)]


def time_flies_slots(player):
    return {slot: char.health - 100 for slot, char in board(player).items() if char.id == TIME_FLIES}


@pytest.mark.parametrize('golden', [(), (1, 2), (2,), (3,)])
@pytest.mark.parametrize('dying, others, expected', [
    # `expected`: slot -> which Time Flies. The dead character stood in slot 2: its spawn order is 2 3 4 1 5 6 7.
    (CAT, (), {2: 1, 3: 2, 4: 3}),  # room for all, though one slot was freed: any free slot is room
    (CAT, (1, 4, 6, 7), {2: 1, 3: 2, 5: 3}),
    (CAT, (1, 4, 5, 6, 7), {2: 1, 3: 2}),  # room for two
    (CAT, (1, 3, 4, 5, 6, 7), {2: 1}),  # a full board: only the slot the death freed
    (BLACK_CAT, (1, 5, 6, 7), {3: 1, 4: 2}),  # the Last Breath's Cat takes a slot first
    (BLACK_CAT, (1, 3, 4, 5, 6, 7), {}),  # ... the only one
])
def test_every_time_flies_in_the_hand_answers_the_same_death_while_there_is_room(golden, dying, others, expected):
    player = make_player(
        characters=[make_character(id=dying, position=2, attack=1, health=1, tribes=['animal'])]
                   + [make_character(position=slot, health=1000) for slot in others],
        hand=numbered_time_flies(3, golden))
    die_together([player.characters[2]])

    assert time_flies_slots(player) == expected
    # in the order of the hand, golden or not; those with no room stay
    assert [char.health - 100 for char in player.hand] == list(range(len(expected) + 1, 4))


def test_a_time_flies_that_found_no_room_answers_the_next_death():
    player = make_player(characters=[make_character(position=slot, health=1000) for slot in range(1, 8)],
                         hand=numbered_time_flies(2))
    die_together([player.characters[3]])
    assert time_flies_slots(player) == {3: 1}
    die_together([player.characters[3]])  # (the first Time Flies itself: a character like any other)
    assert time_flies_slots(player) == {3: 2} and player.hand == []


@pytest.mark.parametrize('in_hand, expected', [
    (1, {5: 1}),
    (2, {5: 1, 1: 2}),
    (3, {5: 1, 1: 2}),  # two slots freed
])
def test_time_flies_fill_the_slots_of_characters_that_die_together(in_hand, expected):
    # All the dead have left before anything is summoned; the first death (the highest slot) brings the cards out.
    player = make_player(characters=[make_character(position=slot, health=1000) for slot in range(1, 8)],
                         hand=numbered_time_flies(in_hand))
    die_together([player.characters[1], player.characters[5]])
    assert time_flies_slots(player) == expected
    assert len(player.hand) == in_hand - len(expected)


def test_summoning_portal_counts_each_time_flies_one_death_brings_out():
    player = make_player(characters=[make_character(id=BLACK_CAT, position=1, attack=1, health=1, tribes=['animal'])],
                         hand=[time_flies(position=1), time_flies(position=2)],
                         treasures=['SBB_TREASURE_SUMMONINGCIRCLE'])
    die_together([player.characters[1]])
    cat, first, second = (board(player)[slot] for slot in (1, 2, 3))
    step = cat.health - 1  # what the first character summoned got (the Cat is a 1/1)
    assert step > 0
    assert (first.health, second.health) == (2 + 2 * step, 2 + 3 * step)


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
    # Attack and Health") doubles that: (4+3+2) x 2 / (4+2) x 2. The regular one that
    # comes out after it is doubled the same way: (2+3+2) x 2 / (2+2) x 2.
    golden = make_character(id=TIME_FLIES, attack=4, health=4, golden=True, tribes=['animal'], position=0,
                            own_stats=True)
    plain = make_character(id=TIME_FLIES, attack=2, health=2, tribes=['animal'], position=1, own_stats=True)
    player = make_player(
        characters=[make_character(id=BLACK_CAT, attack=1, health=1, tribes=['animal'], position=1),
                    make_character(id='SBB_CHARACTER_PROSPERO', attack=7, health=100000, position=5,
                                   tribes=['animal', 'good', 'mage'])],
        hand=[golden, plain],
        treasures=['SBB_TREASURE_SURGINGSTONE'],
    )
    fight(player, hits_hard_and_first(), limit=1)

    arrived = [char for char in board(player).values() if char.id == TIME_FLIES]
    assert [(char.attack, char.health) for char in arrived] == [(18, 12), (14, 8)]


# -- What the game shows of a card in the hand: its own stats with what the board lends ------------------------------

WORLD_TREE = 'SBB_TREASURE_RADIANTPRISM'
FAIRY_GODMOTHER = 'SBB_CHARACTER_FAIRYGODMOTHER'
STING = 'SBB_TREASURE_STING'
POWER_ORB = 'SBB_TREASURE_POWERSTONE'
MOONSONG_HORN = 'SBB_TREASURE_POWERGEM'
MONKEYS_PAW = 'SBB_TREASURE_HEXINGWAND'
EYE_OF_ARES = 'SBB_TREASURE_EYESOFARES'
SWORD_OF_FIRE_AND_ICE = 'SBB_TREASURE_SWORDOFFIREANDICE'


def shown_in_hand(attack, health, **kwargs):
    """A Time Flies as the log shows it in the hand: the stats on it, with whatever its board lends already in."""
    return make_character(id=TIME_FLIES, attack=attack, health=health, tribes=['animal'], position=1, **kwargs)


def arrives(treasures=(), hand=None, back=(), limit=1):
    """The Time Flies that comes out of the hand when the character in slot 1 dies."""
    player = make_player(characters=[make_character(position=1), *back], treasures=list(treasures),
                         hand=[hand or shown_in_hand(2, 2)])
    fight(player, hits_hard_and_first(), limit=limit)
    flies = [char for char in board(player).values() if char.id == TIME_FLIES]
    assert len(flies) == 1
    return flies[0].attack, flies[0].health


@pytest.mark.parametrize('treasure', [POWER_ORB, MOONSONG_HORN])
def test_a_hand_card_is_shown_with_what_the_board_lends_it_and_arrives_as_shown(treasure):
    # Player.log 2026-12-16: 5/5 in the hand under Moonsong Horn and a Fairy Godmother, 2/2 as it was created, 5/5 once
    # lent again (the same in Player-prev.log 2026-12-09: 3/3 in the hand under a Power Orb, 2/2 on arrival, 3/3).
    # The board's +1/+1 is in the 3/3 it is shown with, so it must not be added again.
    assert arrives([treasure], shown_in_hand(3, 3)) == (3, 3)


def test_a_hand_card_learned_from_a_fight_is_lent_what_the_board_lends_when_it_arrives():
    # What a fight reveals of an opponent's hand is the card as it was created: its own stats (`own_stats`).
    assert arrives([POWER_ORB], shown_in_hand(2, 2, own_stats=True)) == (3, 3)


def test_the_world_tree_makes_a_hand_card_good_for_the_auras_that_are_for_good_characters():
    # Fairy Godmother: "Your other Good characters have +2/+2". Under The World Tree the Animal counts as Good, so it is
    # lent +2/+2 plus Moonsong Horn's +1/+1, and is shown with both (Player.log 2026-12-16, rounds 14 and 15).
    godmother = make_character(id=FAIRY_GODMOTHER, attack=4, health=4, tribes=['good', 'fairy', 'mage'], position=7)
    assert arrives([WORLD_TREE, MOONSONG_HORN], shown_in_hand(5, 5), back=[godmother]) == (5, 5)
    assert arrives([MOONSONG_HORN], shown_in_hand(3, 3), back=[godmother]) == (3, 3)  # (no Tree: no Godmother's)


def test_what_stands_in_a_position_is_not_in_what_a_hand_card_is_shown_with():
    # Sting: "Your first character has +10 Attack". A card in the hand is in no slot, so the 3/3 it is shown with is its
    # own 2/2 and the Power Orb's +1/+1; it gets the Sting's +10 where it arrives, in the first slot.
    assert arrives([STING, POWER_ORB], shown_in_hand(3, 3)) == (13, 3)
    # Sword of Fire and Ice: "front row +6 Health", "back row +6 Attack"; a hand card is in neither row (a Court Wizard,
    # a 4/2 card, showed 10/4 in the hand under it: corpus 2026-12-07).
    assert arrives([SWORD_OF_FIRE_AND_ICE], shown_in_hand(2, 2)) == (2, 8)


def with_others(count, **character):
    """Characters behind the one in slot 1, so that the side starts with `count`."""
    return [make_character(position=slot, **character) for slot in range(2, count + 1)]


@pytest.mark.parametrize('count, shown, arrived', [
    (5, (7, 7), (7, 7)),  # (it would be the sixth: the Paw's +5/+5 is in what it is shown with)
    (6, (2, 2), (7, 7)),  # (it would be the seventh: not in it, though the six have it, and it gets it on arrival)
    (7, (2, 2), (2, 2)),
])
def test_a_hand_card_counts_itself_for_what_depends_on_how_many_you_start_with(count, shown, arrived):
    # Monkey's Paw: "Your characters have +5/+5 if you started with fewer than 7." In Player-prev.log 2026-12-20 the
    # cards in the hand always showed the 5/5 beside a board of 5 and never beside one of 6 (19 changes), and a
    # Time Flies shown 2/2 beside a board of 6 arrived 7/7 (fight 10).
    assert arrives([MONKEYS_PAW], shown_in_hand(*shown), back=with_others(count)) == arrived


@pytest.mark.parametrize('others, shown', [(3, (4, 2)), (2, (4, 2)), (1, (2, 2))])
def test_a_hand_card_counts_itself_for_fallen_angel_too(others, shown):
    # Hypothesis (no log): "+2 Attack if you start with three Evil characters", an Evil hand card being one of them.
    player = make_player(characters=[make_character(position=slot, tribes=['evil']) for slot in range(1, others + 1)],
                         hero='SBB_HERO_FALLENANGEL',
                         hand=[make_character(id=TIME_FLIES, attack=shown[0], health=shown[1], tribes=['evil'])])
    assert (player.hand[0].attack, player.hand[0].health) == (2, 2)


@pytest.mark.parametrize('ours', (True, False))
def test_eye_of_ares_is_in_a_hand_card_only_when_it_is_yours(ours):
    # "BOTH player's characters have +5 Attack": the opponent's begins with the fight, after the hand was last shown
    # (on the board too: corpus 2026-12-10, a 109/64 in the shop started the fight 114/64). Either way it arrives with 5.
    player = make_player(characters=[make_character(position=1)], treasures=[EYE_OF_ARES] if ours else [],
                         hand=[shown_in_hand(7 if ours else 2, 2)])
    enemy = make_player(characters=[make_character(attack=1000, health=1000)],
                        treasures=[BOOTS] + ([] if ours else [EYE_OF_ARES]))
    fight(player, enemy, limit=1)
    assert [(char.attack, char.health) for char in board(player).values()] == [(7, 2)]


def test_a_hand_card_arrives_with_what_the_board_lends_when_it_arrives_not_what_it_lent_when_shown():
    # The Godmother's +2/+2 is in the 4/4 shown, and she dies (she is the character in slot 1) before it comes out: it
    # arrives with its own 2/2.
    godmother = make_character(id=FAIRY_GODMOTHER, attack=4, health=4, tribes=['good', 'fairy', 'mage'], position=1)
    player = make_player(characters=[godmother], treasures=[WORLD_TREE], hand=[shown_in_hand(4, 4)])
    fight(player, hits_hard_and_first(), limit=1)
    flies = [char for char in board(player).values() if char.id == TIME_FLIES]
    assert [(char.attack, char.health) for char in flies] == [(2, 2)]
