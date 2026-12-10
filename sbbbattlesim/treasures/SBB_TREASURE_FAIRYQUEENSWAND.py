from sbbbattlesim.action import Buff, Aura, ActionReason
from sbbbattlesim.treasures import Treasure


class TreasureType(Treasure):
    display_name = 'Fairy Queen\'s Wand'
    aura = True

    _level = 7

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        stats = self.times(7)
        self.aura = Aura(reason=ActionReason.FAIRY_QUEENS_WAND, source=self, health=stats, attack=stats)
