"""
Every random choice in a fight goes through the fight's rng (fight(rng=...), reachable as player.rng), so a fight can
run on its own generator or be replayed with chosen outcomes. And the fight observer sees what happens.
"""
import ast
import pathlib
import random
import sys
import warnings
from collections import Counter

import pytest

from sbbbattlesim import fight, utils
from tests import make_player, make_character

PACKAGE = pathlib.Path(utils.__file__).parent
RANDOM_FUNCTIONS = ('random', 'choice', 'choices', 'sample', 'shuffle', 'randint', 'randrange', 'uniform', 'seed',
                    'getrandbits', 'gauss', 'triangular')


def c(id, position, attack=5, health=5, tribes=(), golden=False):
    return make_character(id=id, position=position, attack=attack, health=health, tribes=list(tribes),
                          golden=golden, cost=3)


def boards():
    """Two boards that between them reach every random choice in the simulator."""
    a = dict(hero='SBB_HERO_MERLIN', level=6, spells=['SBB_SPELL_FIREBALL', 'SBB_SPELL_POISONAPPLE',
                                                     'SBB_SPELL_LIGHTNINGBOLT', 'SBB_SPELL_MENAGERIE'],
             treasures=['SBB_TREASURE_DECKOFMANYTHINGS', "SBB_TREASURE_JACK'SJUMPINGBEANS",
                        'SBB_TREASURE_ANCIENTSARCOPHAGUS'],
             characters=[c('SBB_CHARACTER_WRETCHEDMUMMY', 1, 6, 3, ['evil', 'monster']),
                         c('SBB_CHARACTER_FRIENDLYGHOST', 2, 3, 4, ['good', 'monster']),
                         c('SBB_CHARACTER_MONSTERBOOK', 3, 7, 3, ['evil', 'monster']),
                         c('SBB_CHARACTER_PUMPKINKING', 4, 10, 10, ['evil', 'monster']),
                         c('SBB_CHARACTER_CERBERUS', 5, 5, 1, ['monster']),
                         c('SBB_CHARACTER_POLYWOGGLE', 6, 30, 30, ['animal']),
                         c('SBB_CHARACTER_TROJANDONKEY', 7, 2, 40, ['animal'])])
    b = dict(hero='SBB_HERO_MERLIN', level=6, spells=['SBB_SPELL_ENFEEBLEMENT', 'SBB_SPELL_DISINTEGRATE',
                                                     'SBB_SPELL_PIGOMORPH', 'SBB_SPELL_FOG'],
             treasures=['SBB_TREASURE_THENINTHBOOKOFMERLIN', 'SBB_TREASURE_ANCIENTSARCOPHAGUS'],
             characters=[c('SBB_CHARACTER_ROBINWOOD', 1, 8, 8, ['good']),
                         c('SBB_CHARACTER_WOMBATSINDISGUISE', 2, 6, 6, ['animal']),
                         c('SBB_CHARACTER_BABAYAGA', 3, 4, 4, ['evil', 'mage']),
                         c('SBB_CHARACTER_WRETCHEDMUMMY', 4, 6, 3, ['evil', 'monster']),
                         c('SBB_CHARACTER_COURTWIZARD', 5, 4, 2, ['good', 'mage']),
                         c('SBB_CHARACTER_FRIENDLYGHOST', 6, 3, 4, ['good', 'monster']),
                         c('SBB_CHARACTER_MONSTERBOOK', 7, 7, 3, ['evil', 'monster'])])
    return make_player(id='a', **a), make_player(id='b', **b)


class RecordingRandom(random.Random):
    """A seeded Random that notes which simulator function asked for each random choice."""

    def __init__(self, seed):
        super().__init__(seed)
        self.calls = Counter()

    def _note(self, method):
        frame = sys._getframe(2)
        self.calls[(frame.f_globals['__name__'], frame.f_code.co_name, method)] += 1

    def choice(self, seq):
        self._note('choice')
        return super().choice(seq)

    def sample(self, population, k, **kwargs):
        self._note('sample')
        return super().sample(population, k, **kwargs)


@pytest.fixture
def global_random_forbidden(monkeypatch):
    """The random module's own functions raise: a fight given an rng must not use them."""
    def forbidden(*args, **kwargs):
        raise AssertionError('the global random module was used')
    for name in RANDOM_FUNCTIONS:
        monkeypatch.setattr(random, name, forbidden)


def test_no_direct_random_calls():
    """No simulator module calls the random module itself (only utils.DEFAULT_RNG refers to it)."""
    offenders = []
    for path in sorted(PACKAGE.rglob('*.py')):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', DeprecationWarning)  # (a card file has an invalid escape in a string)
            tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == 'random':
                offenders.append(f'{path.name}: from random import ...')
            elif (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == 'random'
                  and node.attr in RANDOM_FUNCTIONS):
                offenders.append(f'{path.name}:{node.lineno} random.{node.attr}')
    assert offenders == []


def test_custom_rng_makes_every_choice(global_random_forbidden):
    rng = RecordingRandom(7)
    for _ in range(60):
        fight(*boards(), rng=rng)
    callers = {(module.rsplit('.', 1)[-1], function) for module, function, _ in rng.calls}
    expected = {
        ('combat', 'who_goes_first'), ('combat', 'attack'), ('utils', 'random_start_combat_spell'),
        ('utils', 'random_combat_spell'), ('utils', 'find_stat_extreme_character'),
        ('SBB_CHARACTER_WRETCHEDMUMMY', 'handle'), ('SBB_CHARACTER_FRIENDLYGHOST', 'handle'),
        ('player', 'summon_random'), ('SBB_CHARACTER_POLYWOGGLE', 'handle'),
        
        ('SBB_HERO_MERLIN', 'handle'), ('SBB_TREASURE_JACK\'SJUMPINGBEANS', 'handle'),
        ('SBB_TREASURE_ANCIENTSARCOPHAGUS', 'handle'),
        ('SBB_SPELL_FIREBALL', 'cast'), ('SBB_SPELL_POISONAPPLE', 'cast'), ('SBB_SPELL_LIGHTNINGBOLT', 'cast'),
        ('SBB_SPELL_MENAGERIE', 'cast'), ('SBB_SPELL_ENFEEBLEMENT', 'cast'), ('SBB_SPELL_DISINTEGRATE', 'cast'),
        ('SBB_SPELL_PIGOMORPH', 'cast'),
    }
    assert expected - callers == set()


def test_same_rng_seed_same_fights_and_global_state_untouched():
    state = random.getstate()
    first = [(r.win_id, r.damage) for r in (fight(*boards(), rng=random.Random(3)) for _ in range(20))]
    second = [(r.win_id, r.damage) for r in (fight(*boards(), rng=random.Random(3)) for _ in range(20))]
    assert first == second
    assert random.getstate() == state


def test_default_rng_follows_random_seed():
    random.seed(11)
    first = [(r.win_id, r.damage) for r in (fight(*boards()) for _ in range(20))]
    random.seed(11)
    assert [(r.win_id, r.damage) for r in (fight(*boards()) for _ in range(20))] == first


def test_observer_sees_the_fight():
    seen = []
    a, b = boards()
    fight(a, b, rng=random.Random(5), observer=lambda kind, **details: seen.append((kind, details)))
    kinds = Counter(kind for kind, _ in seen)
    assert kinds['attack'] > 0 and kinds['damage'] > 0 and kinds['spell'] > 0
    deaths = [details['character'] for kind, details in seen if kind == 'death']
    assert len(deaths) == len(a.graveyard) + len(b.graveyard)
    for kind, details in seen:
        if kind == 'attack':
            assert details['attacker'].player is not details['defender'].player
        elif kind == 'damage':
            assert details['amount'] > 0


def test_observer_sees_each_ability_fire_and_finish():
    """'trigger' and 'trigger_end' come in nested pairs, and what a Last Breath does happens between its own pair."""
    from sbbbattlesim import events
    seen = []
    a, b = boards()
    fight(a, b, rng=random.Random(5), observer=lambda kind, **details: seen.append((kind, details)))
    assert events.watched == 0  # (the fight is no longer watched once it ends)
    open_ = []
    for kind, details in seen:
        if kind == 'trigger':
            open_.append(details['source'])
        elif kind == 'trigger_end':
            assert open_.pop() is details['source']
    assert not open_
    last_breaths = [i for i, (kind, d) in enumerate(seen) if kind == 'trigger' and d['event'] == 'OnLastBreath']
    assert last_breaths
    # a summon by a Last Breath (Monster Book, Friendly Ghost, Pumpkin King...) comes inside some ability's pair
    depth, summons_inside = 0, 0
    for kind, _ in seen:
        depth += {'trigger': 1, 'trigger_end': -1}.get(kind, 0)
        summons_inside += kind == 'summon' and depth > 0
    assert summons_inside > 0


def test_an_unwatched_fight_tells_nobody_of_abilities():
    from sbbbattlesim import events
    a, b = boards()
    fight(a, b, rng=random.Random(5))
    assert events.watched == 0
