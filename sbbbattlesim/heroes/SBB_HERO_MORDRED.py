from sbbbattlesim.action import Aura
from sbbbattlesim.events import OnDeath
from sbbbattlesim.heroes import Hero


class MordredOnDeath(OnDeath):
    """The first time one of your characters dies each brawl, summon the leftmost character from your hand.

    Summoned where the character died, after its own last breath and before Time Flies (priority -15 vs -20). The
    first death uses it up even when the hand is empty or there's no room.
    """
    last_breath = False
    summons_from_hand = True

    def handle(self, stack, reason, *args, **kwargs):
        if not self.source.claim_once():
            return
        player = self.manager.player
        if player.hand:
            player.summon_from_hand(self.manager.position, min(player.hand, key=lambda char: char.position))


class HeroType(Hero):
    display_name = 'Mordred'
    aura = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(event=MordredOnDeath, source=self, priority=-15)
