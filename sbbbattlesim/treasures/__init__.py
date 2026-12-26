import logging
import pkgutil
import typing
from collections import OrderedDict

from sbbbattlesim.events import EventManager, OncePerBrawl

logger = logging.getLogger(__name__)

logic_path = __path__


class Treasure(EventManager, OncePerBrawl):
    display_name = ''
    id = ''

    _level = 0

    # What a treasure contributes to the fight, declared here and read by the player/engine (so no id checks there):
    is_mimic = False  # the Mimic: doubles the player's other treasures (see `times`)
    attacks_first = False  # "you attack first" (Hermes' Boots); the engine counts these, see combat.who_goes_first

    def __init__(self, player: 'Player', multiplier: int = 0):
        self.player = player
        self.multiplier = multiplier
        self.aura = None

    def times(self, n: int = 1) -> int:
        """`n` times what this treasure does, once for the treasure and once more for each doubling it gets.

        The one place the Mimic/Collector model lives. `multiplier` is how many extra copies of itself the treasure
        has: 1 for the Mimic ("doubles your other treasures"), 1 for the Celestial Tiger hero on a treasure of level 2
        or 3 (not when its player is knocked out and fights as a ghost: TO-037), set by Player.add_treasure. They add up, so with both a treasure does everything 3 times (not 2).
        The additive stacking is a HYPOTHESIS (the sim's own model; no log has had Mimic and Collector together).
        Use it for stats (`self.times(5)`), repeated effects (`range(self.times())`) and extra triggers.
        """
        return n * (self.multiplier + 1)

    def extra_support_applications(self) -> int:
        """How many extra times this treasure makes each of its player's Supports apply (Evil Eye). The player sums
        these over its treasures; see `Support.applications`."""
        return 0

    def extra_casts(self, spell_id: str) -> int:
        """How many extra times this treasure makes the player cast a spell they start the fight with (Wand of
        Weirding, Forking Rod). The player sums these over its treasures."""
        return 0

    def register_start_spells(self):
        """Register the spells this treasure casts at the start of the brawl (Deck of Many Things). Called as the fight
        is set up, after its player's held spells are registered: they are cast first, and all of one player's before
        the other's (TO-049)."""

    def count_starting_board(self):
        """
        Settle an effect that depends on the characters its player starts the fight with ("if you started with ...").
        Called once, when the board is set up and before any effect plays. What such an aura lends, the starting
        characters already have in their stats, so it is recorded as lent to them (`Player.add_aura(setup=True)`).
        """

    def pretty_print(self):
        return self.display_name

    def valid(self):
        return self._level != 0


class Registry(object):
    treasures = OrderedDict()
    auto_registered = False

    def __getitem__(self, item):
        return self.treasures.get(item, Treasure)

    def __getattr__(self, item):
        return getattr(self.treasures, item)

    def __contains__(self, item):
        return item in self.treasures

    def register(self, name, treasure):
        assert name not in self.treasures
        treasure.id = name
        self.treasures[name] = treasure
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'Registered {name} - {treasure}')

    def filter(self, _lambda: typing.Callable[[type], bool] =lambda treasure_cls: True):
        return (treasure_cls for treasure_cls in self.values() if _lambda(treasure_cls))

    def autoregister(self):
        if self.auto_registered:
            return
        self.auto_registered = True

        for _, name, _ in pkgutil.iter_modules(logic_path):
            treasure = __import__(name, globals(), locals(), ['TreasureType'], 1)
            self.register(name, treasure.TreasureType)


registry = Registry()
