"""
What sbbfight itself promises: odds, counts, following and steering a fight, what it does with boards it can't play; and the
rules that real fights corrected in the Rust engine. The rules of the game at large are tested by the suite in tests/, which
runs on this engine too (SBB_ENGINE=rust: see conftest.py).
"""
import threading
import time

import pytest

import sbbfight
from sbbfight import CARDS, Watcher, Who, simulate, watch

CROC, TIME_FLIES, BLACK_CAT, CAT = ('SBB_CHARACTER_CAPTAINCROC', 'SBB_CHARACTER_LEAPFROG', 'SBB_CHARACTER_BLACKCAT',
                                    'SBB_CHARACTER_CAT')


def char(id, position=1, attack=1, health=1, golden=False, **more):
    return {'id': id, 'position': position, 'attack': attack, 'health': health, 'golden': golden, 'cost': 3,
            'tribes': sorted(CARDS[id].tribes) if id in CARDS else [], 'quest_counter': 0} | more


def side(*characters, hero='', **more):
    return {'hero': hero, 'level': 1, 'characters': list(characters)} | more


def followed(boards, seed=0, choose=None, turns=None):
    """(what happened, how it ended) of one fight."""
    events = []

    class Follower(Watcher):
        def saw(self, kind, board, *what):
            events.append((kind, *what))

        def choose(self, kind, by, options):
            return choose(kind, by, options) if choose else None
    return events, watch(boards, Follower(), seed, turns)


def summoned(events, player='me'):
    return [what[1].id for what in events if what[0] == 'summon' and what[1].player == player]


STRONG = char('SBB_CHARACTER_BABYROOT', attack=90, health=90)


# --- odds ---

def test_odds_add_up_and_a_seed_repeats_them():
    boards = {'me': side(char(BLACK_CAT, attack=3, health=3)), 'them': side(char(BLACK_CAT, attack=3, health=3))}
    odds = simulate(boards, 1001, threads=4, seed=5)
    assert sum(result.count for result in odds.results) == odds.fights == 1001
    assert simulate(boards, 1001, threads=4, seed=5) == odds
    assert {result.win_id for result in odds.results} <= {'me', 'them', None}


def test_damage_is_the_heros_level_plus_the_characters_left():
    boards = {'me': side(STRONG, dict(STRONG, position=2), level=3), 'them': side(char(CAT))}
    result, = simulate(boards, 50).results
    assert (result.win_id, result.damage) == ('me', 3 + 2)


def test_python_runs_on_while_it_simulates():
    """(The tracker's window does: the engine lets go of the GIL.)"""
    boards = {player: side(*(char(BLACK_CAT, slot, 3, 30) for slot in range(1, 8))) for player in ('me', 'them')}
    worker = threading.Thread(target=simulate, args=(boards, 100_000))
    worker.start()
    longest = last = 0
    while worker.is_alive():
        now = time.perf_counter()
        longest, last = max(longest, now - last if last else 0), now
        time.sleep(0.001)
    assert longest < 0.25


def counts(mine, theirs, fights=200, **more):
    return simulate({'me': side(*mine, **more), 'them': side(*theirs)}, fights, seed=1).counts


def test_counts_for_the_overlay():
    weak = char(CAT, attack=0, health=1)
    assert counts([char(BLACK_CAT)], [STRONG])['me']['summons'] == 200  # (its Cat, every time)
    assert counts([char(CAT)], [STRONG], hand=[char(TIME_FLIES, 1, 2, 2)] * 2)['me']['summons'] == 400
    assert counts([char('SBB_CHARACTER_HUMPTYDUMPTY', slot) for slot in (1, 2)], [STRONG])['me']['egg_broke'] == 200
    assert counts([char('SBB_CHARACTER_PRIZEDPIG', attack=9, health=9)], [weak])['me']['prized_pig_survived'] == 200
    assert counts([char('SBB_CHARACTER_POLYWOGGLE', attack=9, health=9)], [weak])['me']['polywoggle_slew'] > 0


def test_hercules_damage_is_his_own_sides():
    hercules = char('SBB_CHARACTER_HERCULES', attack=10, health=10, quest_counter=100)
    both = counts([hercules], [dict(hercules, attack=7)])
    assert (both['me']['hercules_damage'], both['them']['hercules_damage']) == (10 * 200, 7 * 200)


def test_a_finished_quest_counts_no_further():
    nutcracker = char('SBB_CHARACTER_VENGEFULGODMOTHER', attack=0, health=50, quest_counter=1)
    enemies = [char(CAT, slot, 1, 50) for slot in range(1, 5)]
    assert counts([nutcracker], enemies)['me']['nutcracker_hits'] == 200


def lancelot_done(attack, health, victim):
    lancelot = char('SBB_CHARACTER_LANCELOT', attack=attack, health=health, quest_counter=1)
    return counts([lancelot], [victim])['me']['lancelot_done'] / 200


def test_lancelots_quest_counts_what_he_gains_as_he_dies():
    """2026-12-16 fight 24: 24/21, he traded with his victim, the log showed him 26/-8, and the quest was done."""
    # (the Cat has no Attack, so the attack that decides it is his)
    assert lancelot_done(24, 5, char(CAT, attack=0, health=1)) == 1
    dies = {'me': side(char('SBB_CHARACTER_LANCELOT', attack=23, health=5, quest_counter=1)),
            'them': side(char(CAT, attack=9, health=9))}
    first = lambda kind, by, options: options.index('me') if kind == 'first' else None
    events, _ = followed(dies, choose=first)
    assert ('death' in [event[0] for event in events])
    done = simulate(dies, 1000, seed=2).counts['me']['lancelot_done']
    assert 400 < done < 600  # (when he attacks: +2/+2 is 25; attacked, he doesn't slay)
    assert lancelot_done(22, 5, char(CAT, attack=0, health=1)) == 0


# --- following and steering ---

def test_choices_are_offered_and_taken():
    boards = {'me': side(STRONG), 'them': side(*(char(CAT, slot) for slot in (1, 2, 3)))}
    asked = []

    def last(kind, by, options):
        asked.append(kind)
        return options.index('me') if kind == 'first' else len(options) - 1
    events, _ = followed(boards, choose=last)
    attacks = [(event[1].player, event[2].position) for event in events if event[0] == 'attack']
    assert attacks[0] == ('me', 3)
    assert asked[:2] == ['first', 'target']


def test_a_watchers_error_comes_out():
    def broken(*_):
        raise KeyError('oops')
    with pytest.raises(KeyError):
        followed({'me': side(STRONG), 'them': side(char(CAT, 1), char(CAT, 2))}, choose=broken)


@pytest.mark.parametrize('by', ('SBB_CHARACTER_TROJANDONKEY', 'SBB_CHARACTER_WOMBATSINDISGUISE'))
def test_random_summons_never_offer_a_quest_character_or_the_card_itself(by):
    offered = set()

    def note(kind, _, options):
        if kind == 'card':
            offered.update(options)
    for level in range(2, 7):
        for health in (1, 30):
            boards = {'me': side(char(by, 1, 1, health), level=level), 'them': side(char(CAT, 1, 5, 90))}
            followed(boards, choose=note)
    assert offered and not [id for id in offered if 'quest' in CARDS[id].keywords]
    if 'WOMBATS' in by:
        assert by not in offered


# --- boards it can't play as they are ---

def test_an_unknown_card_fights_without_what_it_does():
    unknown = char('SBB_CHARACTER_BRANDNEW', attack=5, health=5)
    boards = {'me': side(unknown, hero='SBB_HERO_BRANDNEW', treasures=['SBB_TREASURE_BRANDNEW'],
                         spells=['SBB_SPELL_BRANDNEW']), 'them': side(char(CAT, attack=1, health=1))}
    result, = simulate(boards, 20).results
    assert result.win_id == 'me'


def test_a_croc_of_unknown_contents_is_refused_also_inside_another():
    for croc in (char(CROC), char(CROC, swallowed=[char(CROC)])):
        with pytest.raises(sbbfight.UnknownCroc):
            simulate({'me': side(croc), 'them': side(char(CAT))}, 1)
    assert simulate({'me': side(char(CROC, swallowed=[])), 'them': side(char(CAT))}, 1).results


def test_numbers_the_log_leaves_out():
    card = char(CAT, cost=-1, quest_counter=-1)
    hand = {key: value for key, value in char(TIME_FLIES, quest_counter=-1).items() if key != 'position'}
    assert simulate({'me': side(card, hand=[hand]), 'them': side(card)}, 5).results


def test_a_bad_board_is_a_value_error():
    for bad in ({'me': side(char(CAT))}, {'me': side(char(CAT, 8)), 'them': side()}, {'me': {}, 'them': side()}):
        with pytest.raises(ValueError):
            simulate(bad, 1)


def test_every_card_of_the_game_is_played():
    assert [card.id for card in CARDS.values() if not card.played] == []


# --- rules that real fights corrected in this engine ---

def test_the_hand_comes_out_in_the_order_it_is_listed_whatever_the_places():
    """2026-12-16 fight 29: the card that came to the hand first comes out first, though it lies further right."""
    hand = [char(TIME_FLIES, 3, 7, 7), char(TIME_FLIES, 1, 2, 2)]
    boards = {'me': side(*(char(CAT, slot) for slot in range(1, 8)), hand=hand), 'them': side(STRONG)}
    _, ending = followed(boards, turns=1)
    flies = [(c['attack'], c['health']) for c in ending.sides['me']['characters'] if c['id'] == TIME_FLIES]
    assert flies in ([(7, 7)], [])
    assert [c['attack'] for c in ending.sides['me']['hand']] == [2]


def test_a_time_flies_is_found_however_many_cards_are_listed_before_it():
    """The engine kept the first four cards of a hand: a fifth is lost only if the game says so (croc-bait-eleven, round 15)."""
    hand = [char(CAT, slot) for slot in (1, 2, 3, 4)] + [char(TIME_FLIES, 4, 2, 2)]
    events, _ = followed({'me': side(char(CAT), hand=hand), 'them': side(STRONG)})
    assert summoned(events) == [TIME_FLIES]


def test_mordred_takes_the_leftmost_card():
    hand = [char('SBB_CHARACTER_BABYROOT', 3, 7, 7), char('SBB_CHARACTER_BABYROOT', 1, 2, 2)]
    boards = {'me': side(char(CAT), hero='SBB_HERO_MORDRED', hand=hand), 'them': side(STRONG)}
    _, ending = followed(boards, turns=1)
    assert [c['attack'] for c in ending.sides['me']['hand']] == [7]


def test_a_golden_papa_bear_leaves_a_golden_mama_bear():
    boards = {'me': side(char('SBB_CHARACTER_PAPABEAR', golden=True)), 'them': side(STRONG)}
    _, ending = followed(boards, turns=1)
    mama, = ending.sides['me']['characters']
    assert mama['id'] == 'SBB_CHARACTER_MAMABEAR_GOLDEN'  # (the game has a card of its own for it)
