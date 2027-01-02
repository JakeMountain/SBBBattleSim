"""
Plays the fights of these tests with the Rust engine (rust/) instead of the Python one: SBB_ENGINE=rust pytest tests

The tests build their players with make_player and look at them after fight(), so that is what this replaces: a player
remembers what it was made of, fight() gives that to the engine, and afterwards the player shows how the engine's fight
left its side. What only makes sense for the Python classes (events, auras, registries) is listed below and left out.
"""
import json
import random
import types
from pathlib import Path

import pytest

import sbbbattlesim
import sbbfight
import tests
from sbbbattlesim.characters import Character
from sbbbattlesim.combat import CombatStats
from sbbbattlesim.events import OnStart
from sbbbattlesim.utils import Tribe

ABOUT_PYTHON_FILES = []
ABOUT_PYTHON = json.loads(Path(__file__).with_suffix('.json').read_text()) if Path(__file__).with_suffix('.json').exists() else {}

_make_player = tests.make_player
_PLAIN = 'SBB_CHARACTER_WEEWILLIEWINKIE'  # (what the engine takes a card it doesn't know for)


_GONE = {id for registry in (sbbbattlesim.character_registry, sbbbattlesim.treasure_registry, sbbbattlesim.spell_registry)
         for id in registry.keys() if id and id not in sbbfight.CARDS}


class _Originals:
    """Where the characters of the starting boards are: the tests keep hold of them, and look at them afterwards."""

    def __init__(self, players):
        self.players = players
        self.at = {(name, char.position): char for name, player in players.items() for char in player.valid_characters()}
        self.dead = {}  # {(player, position, id): original}, those that could come back

    def note(self, kind, *what):
        if kind == 'death' and (what[0].player, what[0].position) in self.at:
            self.dead[what[0]] = self.at.pop((what[0].player, what[0].position))
        elif kind == 'transform':
            self.at.pop((what[0].player, what[0].position), None)
        elif kind == 'summon' and what[0] in self.dead and any(
                treasure.id == 'SBB_TREASURE_PHOENIXFEATHER' for treasure in self.players[what[0].player].treasures):
            self.at[what[0].player, what[0].position] = self.dead.pop(what[0])


class _Watcher(sbbfight.Watcher):
    """Makes the choices with a test's own rng, and tells its observer what the Python engine would."""

    def __init__(self, players, rng, observer):
        self.players, self.rng, self.observer = players, rng or random, observer
        self.died, self.first, self.acting = [], None, []
        self.originals = _Originals(players)
        self.acted = set()  # {(player, id)} of the cards that did something
        self.stats = {}  # of everyone when last seen on the board: {who: (attack, health)}

    def _seen(self, who, board=None, **more):
        attack, health = (board or {}).get(who, (0, 0))
        return _character(self.players[who.player], id=who.id, position=who.position, attack=attack, health=health, **more)

    def saw(self, kind, board, *what):
        self.stats.update(board)
        if kind == 'death':
            self.died.append(what[0])
        elif kind == 'attack' and self.first is None:
            self.first = what[0].player
        elif kind == 'acts':
            self.acted.add((what[0].player, what[0].id))
        self.originals.note(kind, *what)
        if self.observer is None:
            return
        for name, player in self.players.items():
            player.__class__ = _as_after(type(player))
            player.board = {position: None for position in range(1, 8)} | {
                who.position: self._seen(who, board) for who in board if who.player == name}
        if kind == 'attack':
            self.observer(kind, attacker=self._seen(what[0], board), defender=self._seen(what[1], board))
        elif kind == 'damage':
            self.observer(kind, source=types.SimpleNamespace(id=what[0]), target=self._seen(what[1], board), amount=what[2])
        elif kind == 'death':
            self.observer(kind, character=self._seen(what[0]))
        elif kind == 'summon':
            self.observer(kind, character=self._seen(what[0], board, tribes=what[1]))
        elif kind == 'transform':
            self.observer(kind, old=self._seen(what[0]), new=self._seen(what[1], board, tribes=what[2]))
        elif kind == 'spell':
            self.observer(kind, player=self.players[what[0]], spell=what[1], target=None)
        elif kind == 'acts':
            self.acting.append(self._seen(what[0], board))
            self.observer('trigger', source=self.acting[-1], event=_EVENTS.get(what[1], ''))
        elif kind == 'done':
            self.observer('trigger_end', source=self.acting.pop())

    def choose(self, kind, by, options):
        if kind == 'first':
            of = [self.players[name] for name in options]
            return of.index(self.rng.sample(of, 2)[0])
        if kind == 'card':
            of = [sbbbattlesim.spell_registry[option] if option.startswith('SBB_SPELL') else _character(None, id=option)
                  for option in options]
        elif kind == 'order':
            of = [OnStart.__new__(OnStart) for option in options]
            for event, option in zip(of, options):
                event.source = self._seen(option)
        else:
            of = [self._seen(option) for option in options]
        return of.index(self.rng.choice(of))


_EVENTS = {'Last Breath': 'OnLastBreath', 'Slay': 'OnSlay'}


class _Character:
    """A character as a fight left it."""

    def __init__(self, **given):
        self.__dict__.update(given)

    def __getattr__(self, name):
        if name.startswith('__') or not hasattr(Character, name) and name != '_action_history':
            raise AttributeError(name)
        pytest.skip(f"looks at the Python character's own bookkeeping ({name})")

    def __call__(self, *args, **kwargs):
        pytest.skip('goes on with the Python characters after the fight')

    def pretty_print(self):
        return f'{self.id} {self.attack}/{self.health}'


def _character(player, plain=False, **given):
    given = dict(given, tribes={Tribe(tribe) for tribe in given.get('tribes', ())}, player=player, dead=plain)
    card = sbbfight.CARDS.get(given['id']) or sbbfight.Card('', '', 'character', 0, 0, (), ())
    if given['id'] == _PLAIN:
        given['id'] = ''
    return _Character(**given, flying='flying' in card.keywords, ranged='ranged' in card.keywords, _level=card.level,
                      last_breath='last breath' in card.keywords, slay='slay' in card.keywords,
                      support='support' in card.keywords, display_name=card.name,
                      _damage=given.get('max_health', 0) - given.get('health', 0),
                      _base_attack=given.get('attack', 0), _base_health=given.get('max_health', given.get('health', 0)))


# What only the Rust engine knows of a side.
_RUST_ONLY = {'unbought_spells'}


def make_player(id=None, **kwargs):
    player = _make_player(id=id, **{key: value for key, value in kwargs.items() if key not in _RUST_ONLY})
    player.given = tests.PLAYER | kwargs
    return player


def _side(player):
    side = dict(player.given)
    gone = _GONE & {side['hero'], *side['treasures'], *side['spells'], *(char['id'] for char in side['characters'])}
    if gone:
        pytest.skip(f'not in the game any more, so the Rust engine does not know it: {sorted(gone)}')
    side['old_rules'] = sorted(side.get('old_rules') or ())
    side['forked_spells'] = sorted(side.get('forked_spells') or ())
    side['unbought_spells'] = sorted(side.get('unbought_spells') or ())
    side['treasures'] = [treasure or '' for treasure in side['treasures'] or ()]
    side['hand'] = [card if isinstance(card, dict) else dict(tests.CHARACTER, id=card) for card in side['hand'] or ()]
    side['characters'] = [{key: min(value, 10 ** 9) if key in ('attack', 'health') else value
                           for key, value in char.items() if not key.startswith('spawn_')}
                          for char in side['characters']]
    _check_untouched(player)
    side['staged'] = _staged(player)
    return json.loads(json.dumps(side, default=_plain))


def _check_untouched(player):
    """Only what make_player was given goes to the engine: skips the tests that change the player after that."""
    given = {char['position']: char for char in player.given['characters']}
    now = {char.position: char for char in player.valid_characters()}
    hand = [card if isinstance(card, str) else card['id'] for card in player.given['hand'] or ()]
    if given.keys() != now.keys() or len(hand) != len(player.hand) or any(
            (char.attack, char.health) != (given[position]['attack'], given[position]['health'])
            or {'_level', 'ranged', 'slay'} & given[position].keys() | char.__dict__.keys() & {'_level'}
            for position, char in now.items()):
        pytest.skip('changes its Python player before the fight')


def _staged(player):
    """What the test itself does at the start of the brawl, with events of its own (OnStart)."""
    staged = []

    def summon(position, characters, *args, **kwargs):
        staged.append({'summon': [position, [
            dict(tests.CHARACTER, id=char.id, attack=char.attack, health=char.health, golden=char.golden, cost=char.cost,
                 tribes=sorted(tribe.value for tribe in char.tribes)) for char in characters if char is not None]]})
        return []

    player.summon = summon
    player.cast_spell = lambda spell, *args, **kwargs: staged.append({'cast': spell})
    player.despawn = lambda *chars, **kwargs: staged.extend({'die': char.position} for char in chars)
    try:
        for holder in (player, *player.valid_characters()):
            own = [event for kind in list(holder._events) for event in holder.registered(kind)
                   if type(event).__module__.split('.')[0] in _OURS]
            if any(not isinstance(event, OnStart) for event in own):
                pytest.skip('plays an ability that the test made up')
            for event in sorted(own, key=lambda event: (-event.priority, event.seq)):
                event.handle([])
    finally:
        del player.summon, player.cast_spell, player.despawn
    return staged


_OURS = ('tests', 'conftest')  # (the modules of events that a test made)


def _plain(thing):
    if isinstance(thing, Tribe):
        return thing.value
    if isinstance(thing, (set, frozenset, tuple)):
        return sorted(_plain(part) for part in thing)
    return str(getattr(thing, 'id', thing))


def fight(p1, p2, limit=-1, rng=None, observer=None):
    players = {str(p.id): p for p in (p1, p2)}
    watcher = _Watcher(players, rng, observer)
    ending = sbbfight.watch({name: _side(p) for name, p in players.items()}, watcher, turns=None if limit < 0 else limit)
    for name, player in players.items():
        _show(player, name, watcher, ending.sides[name], [(who, watcher.stats.get(who, (0, 0))) for who in watcher.died if who.player == name])
    winner = players[ending.win_id].id if ending.win_id is not None else None
    return CombatStats(win_id=winner, damage=ending.damage, adv_stats={p1.id: {}, p2.id: {}},
                       first_attacker=watcher.first and players[watcher.first].id)


def _now(original, character):
    """The character, as the very object that the starting board had for it."""
    if original is None:
        return character
    original.__class__, original.__dict__ = _Character, character.__dict__
    return original


class _After:
    """What the tests read of a player after a fight. (Mixed into its class then.)"""

    @property
    def characters(self):
        return self.board

    def valid_characters(self, _lambda=lambda char: True):
        return [char for char in self.board.values() if char is not None and _lambda(char)]


def _as_after(cls):
    return cls if issubclass(cls, _After) else type('PlayerAfter', (_After, cls), {})


def _show(player, name, watcher, side, died):
    player.board = {position: None for position in range(1, 8)}
    for char in side['characters']:
        player.board[char['position']] = _now(watcher.originals.at.get((name, char['position'])), _character(player, **char))
    dead = {who: original for who, original in watcher.originals.dead.items() if who.player == name}
    for card in (player.hero, *player.treasures):
        if card is not None:
            card.triggered = (name, card.id) in watcher.acted
    hand = []
    for card in side['hand']:
        hand.append(_character(player, **card))
    player.hand = hand
    player.graveyard = [_now(dead.pop(who, None), _character(player, plain=True, id=who.id, position=who.position, attack=attack, health=health,
                                    max_health=health)) for who, (attack, health) in died]
    player.everywhere = {Tribe(tribe): bonus for tribe, bonus in side['everywhere'].items()}
    player.__class__ = _as_after(type(player))


def take_over():
    tests.make_player = make_player
    sbbbattlesim.fight = fight


def mark(items):
    for item in items:
        name = item.nodeid.removeprefix('tests/')
        for start, why in ABOUT_PYTHON.items():
            if name.startswith(start):
                item.add_marker(pytest.mark.skip(reason=why))
