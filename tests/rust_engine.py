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
from sbbbattlesim.combat import CombatStats
from sbbbattlesim.utils import Tribe

ABOUT_PYTHON_FILES = []
ABOUT_PYTHON = json.loads(Path(__file__).with_suffix('.json').read_text()) if Path(__file__).with_suffix('.json').exists() else {}

_make_player = tests.make_player
_PLAIN = 'SBB_CHARACTER_WEEWILLIEWINKIE'  # (what the engine takes a card it doesn't know for)


class _Watcher(sbbfight.Watcher):
    """Makes the choices with a test's own rng, and tells its observer what the Python engine would."""

    def __init__(self, players, rng, observer):
        self.players, self.rng, self.observer = players, rng or random, observer
        self.died, self.first, self.acting = [], None, []

    def _seen(self, who, board=None, **more):
        attack, health = (board or {}).get(who, (0, 0))
        return _character(self.players[who.player], id=who.id, position=who.position, attack=attack, health=health, **more)

    def saw(self, kind, board, *what):
        if kind == 'death':
            self.died.append(what[0])
        elif kind == 'attack' and self.first is None:
            self.first = what[0].player
        if self.observer is None:
            return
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
            of = [_character(None, id=option) for option in options]
        else:
            of = [self._seen(option) for option in options]
        return of.index(self.rng.choice(of))


_EVENTS = {'Last Breath': 'OnLastBreath', 'Slay': 'OnSlay'}


class _Character(types.SimpleNamespace):
    """A character as a fight left it."""

    def __hash__(self):
        return id(self)

    def __eq__(self, other):
        return self is other

    def pretty_print(self):
        return f'{self.id} {self.attack}/{self.health}'


def _character(player, plain=False, **given):
    given = dict(given, tribes={Tribe(tribe) for tribe in given.get('tribes', ())}, player=player, dead=plain)
    if given['id'] == _PLAIN:
        given['id'] = ''
    card = sbbfight.CARDS.get(given['id']) or sbbfight.Card('', '', 'character', 0, 0, (), ())
    return _Character(**given, flying='flying' in card.keywords, ranged='ranged' in card.keywords, _level=card.level,
                      last_breath='last breath' in card.keywords, slay='slay' in card.keywords,
                      support='support' in card.keywords, display_name=card.name,
                      _damage=given.get('max_health', 0) - given.get('health', 0),
                      _base_attack=given.get('attack', 0), _base_health=given.get('max_health', 0))


def make_player(id=None, **kwargs):
    player = _make_player(id=id, **kwargs)
    player.given = tests.PLAYER | kwargs
    return player


def _side(player):
    side = dict(player.given)
    side['old_rules'] = sorted(side.get('old_rules') or ())
    side['forked_spells'] = sorted(side.get('forked_spells') or ())
    side['treasures'] = [treasure or '' for treasure in side['treasures'] or ()]
    side['hand'] = [card if isinstance(card, dict) else dict(tests.CHARACTER, id=card) for card in side['hand'] or ()]
    # (the test character that summons another one at the start of the brawl)
    side['arrivals'] = [dict(tests.CHARACTER, id=char['spawn_char'].id, position=char['spawn_pos'], attack=0, health=0)
                        for char in side['characters'] if char['id'] == 'SPAWN_TEST']
    side['characters'] = [{key: value for key, value in char.items() if not key.startswith('spawn_')}
                          for char in side['characters']]
    return json.loads(json.dumps(side, default=_plain))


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
        _show(player, ending.sides[name], [who for who in watcher.died if who.player == name])
    winner = players[ending.win_id].id if ending.win_id is not None else None
    return CombatStats(win_id=winner, damage=ending.damage, adv_stats={p1.id: {}, p2.id: {}},
                       first_attacker=watcher.first and players[watcher.first].id)


class _After:
    """What the tests read of a player after a fight. (Mixed into its class then.)"""

    @property
    def characters(self):
        return self.board

    def valid_characters(self, _lambda=lambda char: True):
        return [char for char in self.board.values() if char is not None and _lambda(char)]


def _show(player, side, died):
    player.board = {position: None for position in range(1, 8)}
    for char in side['characters']:
        player.board[char['position']] = _character(player, **char)
    hand = []
    for id in side['hand']:
        hand.append(_character(player, id=id))
    player.hand = hand
    player.graveyard = [_character(player, plain=True, id=who.id, position=who.position) for who in died]
    player.everywhere = {Tribe(tribe): bonus for tribe, bonus in side['everywhere'].items()}
    player.__class__ = type('PlayerAfter', (_After, player.__class__), {})


def take_over():
    tests.make_player = make_player
    sbbbattlesim.fight = fight


def mark(items):
    for item in items:
        name = item.nodeid.removeprefix('tests/')
        for start, why in ABOUT_PYTHON.items():
            if name.startswith(start):
                item.add_marker(pytest.mark.skip(reason=why))
