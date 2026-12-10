from sbbbattlesim.action import Buff, Aura, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.treasures import Treasure
from sbbbattlesim.utils import Tribe


def _heartwood_tribe_shift(tribes: set):
    tribes.discard(Tribe.GOOD)
    tribes.add(Tribe.EVIL)


class TreasureType(Treasure):
    display_name = 'Corrupted Heartwood'
    aura = True

    _level = 2

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        stats = self.times(1)
        self.aura = Aura(reason=ActionReason.CORRUPTED_HEARTWOOD, source=self, attack=stats,
                         _lambda=lambda char: Tribe.ANIMAL in char.tribes or Tribe.TREANT in char.tribes,
                         tribe_shift=_heartwood_tribe_shift)
