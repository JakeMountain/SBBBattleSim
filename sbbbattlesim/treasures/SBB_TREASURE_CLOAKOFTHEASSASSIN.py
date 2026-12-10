import logging

from sbbbattlesim.action import Buff, Aura, ActionReason
from sbbbattlesim.treasures import Treasure

logger = logging.getLogger(__name__)


class TreasureType(Treasure):
    display_name = 'Cloak of the Assassin'
    aura = True

    _level = 3

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        stats = self.times(3)
        self.aura = Aura(reason=ActionReason.CLOAK_OF_THE_ASSASSIN, source=self, health=stats, attack=stats,
                         _lambda=lambda char: char.slay, priority=-999)
