from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.events import OnStart
from sbbbattlesim.treasures import Treasure


class HelmOfTheUglyGoslingOnStartBuff(OnStart):
    priority = 45

    def handle(self, stack, *args, **kwargs):
        for _ in range(bool(self.source.multiplier) + 1):
            characters = self.source.player.valid_characters()
            if not characters:
                return  # (an empty board raised IndexError and ended the simulation)
            lowest = min(char.attack for char in characters)
            weakest = [char for char in characters if char.attack == lowest]
            # A tie on attack is a coin flip, not the leftmost or the lowest health. (A real fight had Soltak Ancient
            # 0/46, Rotten Appletree 0/36 and Baby Root 0/6, and the game chose Baby Root; no other log has a tie.)
            weakest = weakest[0] if len(weakest) == 1 else self.source.player.rng.choice(weakest)
            Buff(reason=ActionReason.HELM_OF_THE_UGLY_GOSLING, source=self.source, targets=[weakest],
                 attack=10, health=10, stack=stack).resolve()


class TreasureType(Treasure):
    display_name = 'Helm of the Ugly Gosling'

    _level = 4

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.player.register(HelmOfTheUglyGoslingOnStartBuff, source=self, priority=45)
