import enum
import logging
import random
from functools import cache

logger = logging.getLogger(__name__)

from sbbbattlesim.spells import registry as spell_registry

# Where a fight's random choices come from. Every random choice goes through the fight's rng (`fight(rng=...)`,
# reachable as `player.rng` from anything that has a player), never the random module directly, so a fight can run
# on its own seeded random.Random, or be replayed with chosen outcomes. The default is the random module itself, so
# its shared generator is used and random.seed() steers fights exactly as before.
DEFAULT_RNG = random

LOKI_SPELLS = (
    '''SBB_SPELL_TESTYOURMIGHT''',  # Magic Research
    '''SBB_SPELL_SUGARANDSPICE''',  # Sugar and Spice
    '''SBB_SPELL_WITCHS'SBREW''',  # Witch's Brew
    '''SBB_SPELL_DRINKMEPOTION''',  # Luna's Grace
    '''SBB_SPELL_SAPMAGIC''',  # Flourish
    '''SBB_SPELL_MONSTERMASH''',  # Worm Root
    '''SBB_SPELL_BELLE'SINFLUENCE''',  # Beauty's Influence
    '''SBB_SPELL_FLAMINGAURA''',  # Burning Palm
    '''SBB_SPELL_STONESKIN''',  # Stoneskin
    '''SBB_SPELL_MERLIN'SHAT''',  # Merlin's Test
    '''SBB_SPELL_ROYALPOWER''',  # Queen's Grace
    '''SBB_SPELL_GIGANTIFY''',  # Gigantify
    '''SBB_SPELL_HUGEIFY''',  # Hugeify
    '''SBB_SPELL_KNIGHTHOOD''',  # Knighthood
    '''SBB_SPELL_EVILTWIN''',  # Evil Twin (listed Magic Research twice)
)
# combat spells could be used and shared between deck, book of merlin and monster book
COMBAT_SPELLS = (
    '''SBB_SPELL_FALLINGSTARS''',
    '''SBB_SPELL_EARTHQUAKE''',
    '''SBB_SPELL_RIDEOFTHEVALKYRIES''',
    '''SBB_SPELL_ANGEL'SBLESSING''',
    '''SBB_SPELL_LIGHTNINGBOLT''',
    '''SBB_SPELL_FIREBALL''',
    '''SBB_SPELL_ENFEEBLEMENT''',
    '''SBB_SPELL_POISONAPPLE''',
    '''SBB_SPELL_DISINTEGRATE''',
    '''SBB_SPELL_PIGOMORPH''',
)

START_OF_FIGHT_SPELLS = (
    '''SBB_SPELL_FALLINGSTARS''',
    '''SBB_SPELL_EARTHQUAKE''',
    '''SBB_SPELL_RIDEOFTHEVALKYRIES''',
    '''SBB_SPELL_ANGEL'SBLESSING''',
    '''SBB_SPELL_LIGHTNINGBOLT''',
    '''SBB_SPELL_FIREBALL''',
    '''SBB_SPELL_ENFEEBLEMENT''',
    '''SBB_SPELL_POISONAPPLE''',
    '''SBB_SPELL_DISINTEGRATE''',
    '''SBB_SPELL_PIGOMORPH''',
    '''SBB_SPELL_BEASTWITHIN''',
    '''SBB_SPELL_MENAGERIE''',
    '''SBB_SPELL_FOG'''
)


class Tribe(enum.Enum):
    ANIMAL = 'animal'
    DRAGON = 'dragon'
    DWARF = 'dwarf'
    EGG = 'egg'
    FAIRY = 'fairy'
    MAGE = 'mage'
    MONSTER = 'monster'
    ROYAL = 'royal'
    PUFF_PUFF = 'puff'
    QUEEN = 'queen'
    TREANT = 'treant'

    GOOD = 'good'
    EVIL = 'evil'

@cache
def get_adjacent_targets(position: int):
    return {
        1: (2,),
        2: (1, 3),
        3: (2, 4),
        4: (3,),
        5: (6,),
        6: (5, 7),
        7: (6,)  # (was (7,): Water Wraith in slot 7 watched itself instead of slot 6)
    }.get(position, ())


@cache
def get_support_targets(position: int, horn=False):
    if horn:
        return [1, 2, 3, 4]
    return {
        5: (1, 2),
        6: (2, 3),
        7: (3, 4)
    }.get(position, ())


@cache
def get_behind_targets(position: int):
    return {
        1: (5,),
        2: (5, 6),
        3: (6, 7),
        4: (7,)
    }.get(position, ())


@cache
def get_spawn_positions(position: int):
    spawn_order = {
        1: (1, 2, 3, 4, 5, 6, 7),
        2: (2, 3, 4, 1, 5, 6, 7),
        3: (3, 4, 2, 1, 5, 6, 7),
        4: (4, 3, 2, 1, 5, 6, 7),
        5: (5, 6, 7, 2, 1, 3, 4),
        6: (6, 7, 5, 3, 2, 1, 4),
        7: (7, 6, 5, 4, 3, 1, 2)
    }

    return spawn_order.get(position, ())


_spell_pools = {}  # (kind, level) -> tuple of spell classes, in registry order


def _spell_pool(kind, level, ids):
    key = (kind, level, len(spell_registry.spells))
    found = _spell_pools.get(key)
    if found is None:
        found = _spell_pools[key] = tuple(spell_registry.filter(
            _lambda=lambda spell_cls: (spell_cls._level <= level or spell_cls._level == 3) and spell_cls.id in ids))
    return found


def random_combat_spell(level: int, rng):
    valid_spells = _spell_pool('combat', level, COMBAT_SPELLS)
    if valid_spells:
        return rng.choice(valid_spells)


def random_start_combat_spell(level: int, rng):
    valid_spells = _spell_pool('start', level, START_OF_FIGHT_SPELLS)
    if valid_spells:
        return rng.choice(valid_spells)


def stat_extreme_characters(player: 'Player', strongest: bool = True) -> list:
    """
    The characters that are "your strongest" (or weakest) on the board, as the game's effects (Robin Wood, the Helm of
    the Ugly Gosling) choose them: the highest (or lowest) Attack, and among those the dearest (or cheapest) card.
    More than one only if they are tied on both; the effect picks one of those at random. Likely, not confirmed: two
    logged fights fit it (Robin Wood took a 6-cost over a 2-cost at equal Attack; the Helm a 2-cost over a 4- and a
    5-cost). Not yet checked in the game: whether slot breaks a tie in Attack and cost, and Juliet's graveyard effects.
    """
    valid_characters = player.valid_characters()
    if not valid_characters:
        return []

    func = max if strongest else min
    sub_char = func(valid_characters, key=lambda char: (char.attack, char.cost, char.position))
    return [char for char in valid_characters if char.attack == sub_char.attack and char.cost == sub_char.cost]


def find_stat_extreme_character(player: 'Player', strongest: bool = True):
    sub_chars = stat_extreme_characters(player, strongest)
    return player.rng.choice(sub_chars) if sub_chars else None


def find_strongest_character(player: 'Player'):
    return find_stat_extreme_character(player, strongest=True)


def find_weakest_character(player: 'Player'):
    return find_stat_extreme_character(player, strongest=False)

# DO NOT DO THIS
# TODO Summon random character with conditions
# DO NOT DO THIS
