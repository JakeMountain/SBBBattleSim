from sbbbattlesim.action import ActionReason, Aura
from sbbbattlesim.events import OnSetup
from sbbbattlesim.start_of_brawl import Setup
from sbbbattlesim.treasures import Treasure


class EyeOfAresOnSetup(OnSetup):
    """
    "BOTH player's characters": the opponent's starting characters show the +5 already (they had 5 less in the shop:
    corpus 2026-12-07 and 2026-12-10), so it is recorded as lent to them, and a copy of one leaves it behind.
    """

    def handle(self, stack, *args, **kwargs):
        self.source.player.opponent.add_aura(self.source.aura, setup=True)


class TreasureType(Treasure):
    display_name = 'Eye of Ares'
    aura = True

    _level = 3

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        attack = self.times(5)
        self.aura = Aura(reason=ActionReason.EYE_OF_ARES_BUFF, source=self, attack=attack)
        self.player.register(EyeOfAresOnSetup, priority=Setup.EYE_OF_ARES, source=self)

