import logging
import pkgutil
import traceback
import typing
from collections import OrderedDict

from sbbbattlesim.events import OncePerBrawl

logger = logging.getLogger(__name__)

logic_path = __path__


class Hero(OncePerBrawl):
    display_name = ''
    id = ''

    attacks_first = False  # "You attack first" (Sad Dracula); the engine counts these, see combat.who_goes_first
    doubles_treasures_up_to_level = 0  # treasures of this level or less count double (Celestial Tiger); see Treasure.times
    support_bonus = (0, 0)  # what each of your Supports lends on top of its own stats (Pup); see action.Support

    def __init__(self, player: 'Player'):
        self.player = player
        self.aura = None

    def count_starting_board(self):
        """
        Settle an effect that depends on the characters its player starts the fight with ("if you started with ...").
        Called once, when the board is set up and before any effect plays. What such an aura lends, the starting
        characters already have in their stats, so it is recorded as lent to them (`Player.add_aura(setup=True)`).
        """

    def pretty_print(self):
        return self.display_name


class Registry(object):
    heroes = OrderedDict()
    auto_registered = False

    def __getitem__(self, item):
        return self.heroes.get(item, Hero)

    def __getattr__(self, item):
        return getattr(self.heroes, item)

    def __contains__(self, item):
        return item in self.heroes

    def register(self, name, hero):
        assert name not in self.heroes
        hero.id = name
        self.heroes[name] = hero
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'Registered {name} - {hero}')

    def filter(self, _lambda: typing.Callable[[type], bool] = lambda hero_cls: True):
        return (hero_cls for id, hero_cls in self.heroes.items() if _lambda(hero_cls))

    def autoregister(self):
        if self.auto_registered:
            return
        self.auto_registered = True

        for _, name, _ in pkgutil.iter_modules(logic_path):
            hero = __import__(name, globals(), locals(), ['HeroType'], 1)
            self.register(name, hero.HeroType)


registry = Registry()
