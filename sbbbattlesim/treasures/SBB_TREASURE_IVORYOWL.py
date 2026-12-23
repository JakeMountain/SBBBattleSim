import logging

from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.events import OnStart
from sbbbattlesim.start_of_brawl import StartOfBrawl
from sbbbattlesim.treasures import Treasure

logger = logging.getLogger(__name__)


class IvoryOwlOnStartOnStartBuff(OnStart):
    def handle(self, stack, *args, **kwargs):
        for _ in range(self.source.times()):
            Buff(reason=ActionReason.IVORY_OWL_BUFF, source=self.source, targets=self.source.player.valid_characters(),
                 attack=2, health=2, permanent=True, stack=stack).resolve()


class TreasureType(Treasure):
    display_name = 'Ivory Owl'

    _level = 6

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.player.register(IvoryOwlOnStartOnStartBuff, priority=StartOfBrawl.IVORY_OWL, source=self)
