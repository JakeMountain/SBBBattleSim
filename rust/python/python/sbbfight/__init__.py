"""
Storybook Brawl fights, played by the Rust engine in rust/fight.

    simulate(boards, fights)   plays a fight many times: how often each result comes up
    watch(boards, watcher)     plays it once, for a Watcher that hears what happens and can make the random choices
    own_stats(side, ...)       what a character has by itself, less what its board lends it
    CARDS                      the card database: {card id: Card}

`boards` is {player id: side} for the two players, a side being the plain dict that the tracker's sim_input.py describes:

    {"hero": "SBB_HERO_...", "level": 4, "treasures": ["SBB_TREASURE_..."], "spells": ["SBB_SPELL_..."],
     "characters": [{"id": "SBB_CHARACTER_MEDUSA", "attack": 4, "health": 4, "golden": False, "cost": 4, "position": 1-7,
                     "tribes": ["evil", "monster"], "quest_counter": 0}],
     "hand": [<characters>]}

and optionally "health" (the player's), "knocked_out", "everywhere", "spells_cast", "mihri_buff", "forked_spells",
"unbought_spells" (those of the spells that the player cast without buying them: nothing repeats them), "old_rules"; for a character in the hand "own_stats" (its stats are its own, not as the shop shows them there); and for a
Captain Croc "swallowed". The characters have the stats and types that the game shows as the fight starts.
A card the engine doesn't know or play fights as a character without an ability, or as a hero or treasure that does nothing.
"""
import json
import os
import random
from dataclasses import dataclass, field
from typing import NamedTuple, Optional

from sbbfight import _engine
from sbbfight._engine import UnknownCroc  # a board with a Captain Croc whose "swallowed" isn't given

__all__ = ['simulate', 'watch', 'own_stats', 'Watcher', 'Who', 'Odds', 'Result', 'Ending', 'Card', 'CARDS',
           'EVERYWHERE_STEPS', 'UnknownCroc']
__version__ = _engine.VERSION


class Card(NamedTuple):
    id: str
    name: str
    kind: str  # 'character', 'spell', 'treasure' or 'hero'
    level: int
    cost: int
    tribes: frozenset
    keywords: frozenset
    played: bool  # False: fights are played without what it does (a card that nobody has added to the engine yet)
    for_the_brawl: bool  # a spell that, cast in the shop, does what it does in the brawl that follows


CARDS = {card[0]: Card(*card[:5], frozenset(card[5]), frozenset(card[6]), *card[7:]) for card in _engine.cards()}

# The tribes that have an "everywhere" effect, and what one step of it gives a card, (attack, health): The Chupacabra's
# Slay gives all your Monsters everywhere +1 Attack, a Puff Puff's Last Breath all your Puff Puffs +1/+1 (golden:
# double). A bonus of a tribe is always a whole number of steps.
EVERYWHERE_STEPS = {'monster': (1, 0), 'puff': (1, 1)}


def _json(boards: dict) -> str:
    if len(boards) != 2:
        raise ValueError(f'a fight has two players, not {len(boards)}')
    return json.dumps([[player, _side(side)] for player, side in boards.items()])


def _side(side: dict) -> str:
    side = dict(side, hero=side.get('hero') or '')
    # (what isn't known is left out)
    return {key: value for key, value in side.items() if value is not None}


# --- the odds ---------------------------------------------------------------------------------------------------

class Result(NamedTuple):
    """A result of a fight and how often it came up."""
    win_id: Optional[str]  # None: a draw
    damage: int
    count: int


@dataclass
class Odds:
    fights: int
    results: list  # [Result]
    counts: dict  # {player id: {what (_engine.COUNTS): its sum over all the fights}}


def simulate(boards: dict, fights: int, threads: int = 1, seed: int = None) -> Odds:
    """Plays the fight `fights` times. Python runs on meanwhile, so other threads (a window) don't wait for it."""
    seed = random.getrandbits(64) if seed is None else seed
    results, counts = _engine.simulate(_json(boards), fights, seed, min(threads, os.cpu_count() or 1))
    return Odds(fights, [Result(*result) for result in results],
                {player: dict(zip(_engine.COUNTS, sums)) for player, sums in zip(boards, counts)})


# --- following one fight ----------------------------------------------------------------------------------------

class Who(NamedTuple):
    """A card in a fight. `position` is 1-7, None for what isn't on the board (a hero, a treasure, a spell)."""
    player: str
    position: Optional[int]
    id: str


class Watcher:
    """
    Follows a fight (`watch`). Override what you need.

    `saw(kind, board, *what)`: something happened. `board` is {Who: (attack, health)} of the living characters, as they
    stand now.
        'attack'     attacker, defender, ranged: the blows are about to land, after everything that plays before them (TO-039:
                     a Medusa's defender is the Statue)
        'damage'     source (a card id, '' if nothing in particular), target, amount
        'death'      who: a character left the board
        'summon'     who (already in its place), its tribes there
        'transform'  old, new, the new one's tribes there
        'spell'      player, spell (a card id): cast during the brawl, its start included
        'acts'       who, word: an ability of this card plays (word: 'Last Breath', 'Slay', 'Spell' or ''). Everything until
                     its 'done' is its doing, what it sets off included, each with its own 'acts' and 'done'. Many
                     change nothing.
        'done'
        'end'        the fight is over
    """

    def saw(self, kind: str, board: dict, *what):
        pass

    def choose(self, kind: str, by: Optional[Who], options: list) -> Optional[int]:
        """
        A random choice: the number of one of the options, or None to leave it to chance. `by`: the card acting, None if
        none is.
            'first'      who attacks first, when neither side has the better claim: player ids
            'target'     whom an attack goes at: [Who]
            'character'  whom an effect is for: [Who]
            'card'       a random summon, transform or spell: card ids
            'order'      which of these acts next, where the game leaves that to chance: [Who]
        """


class _Bridge:
    """What the engine calls: plain tuples in, the Watcher's classes out."""

    def __init__(self, watcher: Watcher):
        self.watcher = watcher

    def saw(self, kind, what, board):
        what = [Who(*part) if isinstance(part, tuple) else frozenset(part) if isinstance(part, list) else part
                for part in what]
        self.watcher.saw(kind, {Who(*who): (attack, health) for who, attack, health in board}, *what)

    def choose(self, kind, by, options):
        if kind in ('target', 'character', 'order'):
            options = [Who(*option) for option in options]
        return self.watcher.choose(kind, by and Who(*by), options)


@dataclass
class Ending:
    win_id: Optional[str]
    damage: int
    # {player id: {"characters": [as in the input, with "max_health" too], "hand": [the same], "everywhere": {tribe: (attack,
    # health)}, "swallowed": {position of each Captain Croc it started with: [(attack, health) that last, of each card]}}}
    sides: dict = field(default_factory=dict)


def watch(boards: dict, watcher: Watcher, seed: int = 0, turns: int = None) -> Ending:
    """Plays the fight once. `seed` is for the choices the watcher leaves open. After `turns` attacks in turn it stops,
    and nobody has won (0: only the start of the brawl)."""
    return Ending(*_engine.watch(_json(boards), _Bridge(watcher), seed, turns))


# --- characters by themselves -----------------------------------------------------------------------------------

def own_stats(side: dict, zone: str, index: int) -> dict:
    """
    {'attack', 'health', 'tribes'} that a character shown in the shop has by itself: what its side's board shows of it,
    less what that board lends it (auras, Supports, a Scion of the Storm's or Crafty's own aura). `side` is as it stood
    when the character was shown so; the character is `side[zone][index]`, `zone` being 'characters' or 'hand'. What a
    Captain Croc is given as "swallowed" is this, off the board it was swallowed from: by the fight, that board is gone.
    """
    attack, health, tribes = _engine.own_stats(json.dumps(_side(side)), zone == 'hand', index)
    return {'attack': attack, 'health': health, 'tribes': sorted(tribes)}
