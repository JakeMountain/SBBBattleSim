import logging

from sbbbattlesim.action import Buff, Aura, ActionReason
from sbbbattlesim.events import OnDeath
from sbbbattlesim.treasures import Treasure

logger = logging.getLogger(__name__)


class CoinOfCharonOnDeath(OnDeath):
    last_breath = False

    def handle(self, stack, reason, *args, **kwargs):
        if self.manager._level < 2:
            return

        if not self.source.claim_once():
            return

        for _ in range(self.source.times()):
            Buff(reason=ActionReason.COIN_OF_CHARON, source=self.source, targets=[self.manager],
                 attack=4, health=4, permanent=True, stack=stack).execute()


class TreasureType(Treasure):
    name = 'Coin of Charon'
    aura = True

    _level = 4

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(event=CoinOfCharonOnDeath, source=self, priority=400)
