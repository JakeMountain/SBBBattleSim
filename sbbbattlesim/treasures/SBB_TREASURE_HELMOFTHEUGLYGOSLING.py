from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.events import OnStart
from sbbbattlesim.start_of_brawl import StartOfBrawl
from sbbbattlesim.treasures import Treasure
from sbbbattlesim.utils import stat_extreme_characters


class HelmOfTheUglyGoslingOnStartBuff(OnStart):
    def handle(self, stack, *args, **kwargs):
        for _ in range(bool(self.source.multiplier) + 1):
            # "Your weakest character", as Robin Wood's: the lowest Attack, and of those the cheapest (utils.stat_extreme_
            # characters). A real fight had Soltak Ancient 0/46 (cost 4), Rotten Appletree 0/36 (cost 5) and Baby
            # Root 0/6 (cost 2) tied at 0 Attack, and the game chose Baby Root; a random pick would have done so 1 time in 3.
            weakest = stat_extreme_characters(self.source.player, strongest=False)
            if not weakest:
                return  # (an empty board raised IndexError and ended the simulation)
            weakest = weakest[0] if len(weakest) == 1 else self.source.player.rng.choice(weakest)
            Buff(reason=ActionReason.HELM_OF_THE_UGLY_GOSLING, source=self.source, targets=[weakest],
                 attack=10, health=10, stack=stack).resolve()


class TreasureType(Treasure):
    display_name = 'Helm of the Ugly Gosling'

    _level = 4

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.player.register(HelmOfTheUglyGoslingOnStartBuff, source=self, priority=StartOfBrawl.UGLY_GOSLING_HELM)
