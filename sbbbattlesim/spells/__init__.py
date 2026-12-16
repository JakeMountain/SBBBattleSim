import logging
import pkgutil
import typing
from collections import OrderedDict

from sbbbattlesim.start_of_brawl import StartOfBrawl

logger = logging.getLogger(__name__)

logic_path = __path__


class Spell:
    display_name = ''
    id = ''
    _level = 0
    targeted = False
    priority = StartOfBrawl.ORDINARY  # the order of the spells you start the fight with (start_of_brawl.py)
    attacks_first = False  # "You attack first this brawl" (Hermes' Magic Beans); see combat.who_goes_first
    # A spell whose effect is a buff to your own characters ("Give your characters +1/+1 permanently", "+4 Attack this
    # brawl"): the board a fight starts from already has it, whoever's board it is, so a spell sitting in the player's
    # Spell zone isn't cast again at the start of the brawl (Blessing of Athena; Ride of the Valkyries: yours in
    # Player.log 2026-12-16 #6 and #26, an opponent's in #15 and shared-beauty #11, no FX and no buff at the start).
    # It can still be cast at the start by an effect that casts a random spell then (Deck of Many Things). Not for a
    # spell that needs the enemy (damage, Shrivel, Poison Apple, Pigomorph): none can act in the shop.
    acts_in_the_shop = False


    def __init__(self, player: 'Player'):
        self.player = player

    def cast(self, target: 'Character' = None, *args, **kwargs):
        raise NotImplementedError

    @classmethod
    def filter(cls, char):
        return True

    @classmethod
    def valid(cls):
        return cls._level != 0

    def pretty_print(self):
        return self.display_name


class Registry(object):
    spells = OrderedDict()
    auto_registered = False

    def __getitem__(self, item):
        return self.spells.get(item, Spell)

    def __getattr__(self, item):
        return getattr(self.spells, item)

    def __contains__(self, item):
        return item in self.spells

    def register(self, name, spell):
        assert name not in self.spells, name
        assert spell.valid(), name
        spell.id = name
        self.spells[name] = spell
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'Registered {name} - {spell}')

    def filter(self, _lambda: typing.Callable[[type], bool] = lambda spell_cls: True):
        return (spell_cls for spell_cls in self.spells.values() if _lambda(spell_cls))

    def autoregister(self):
        if self.auto_registered:
            return
        self.auto_registered = True

        for _, name, _ in pkgutil.iter_modules(logic_path):
            spell = __import__(name, globals(), locals(), ['SpellType'], 1)
            self.register(name, spell.SpellType)


registry = Registry()
