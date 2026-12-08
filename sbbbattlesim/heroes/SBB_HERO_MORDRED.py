from sbbbattlesim.action import Aura
from sbbbattlesim.events import OnDeath
from sbbbattlesim.heroes import Hero


class MordredOnDeath(OnDeath):
    """The first time one of your characters dies each brawl, summon the leftmost character from your hand.

    Summoned where the character died, after its own last breath and before Time Flies (priority -15 vs -20). The
    first death uses it up even when the hand is empty or there's no room.
    """
    last_breath = False

    def handle(self, stack, reason, *args, **kwargs):
        mordred = self.source
        if mordred.used:
            return
        mordred.used = True
        player = self.manager.player
        if not player.hand:
            return
        leftmost = min(player.hand, key=lambda char: char.position)
        if player.summon(self.manager.position, [leftmost], *args, **kwargs):
            player.hand.remove(leftmost)


class HeroType(Hero):
    display_name = 'Mordred'
    aura = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.used = False
        self.aura = Aura(event=MordredOnDeath, source=self, priority=-15)
