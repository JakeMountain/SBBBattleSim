from sbbbattlesim.action import Aura
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe


class TimeFliesFromHand(OnDeath):
    """When one of your characters dies, summon a Time Flies from your hand where it died.

    Revived-game logs show one Time Flies per death (two in hand need two deaths), placed with the
    normal spawn order from the dead character's slot, after that character's own last breath summons.
    """
    last_breath = False

    def handle(self, stack, reason, *args, **kwargs):
        player = self.manager.player
        time_flies = next((char for char in player.hand if char.id == CharacterType.id), None)
        if time_flies is None:
            return
        if player.summon(self.manager.position, [time_flies], *args, **kwargs):
            player.hand.remove(time_flies)


class CharacterType(Character):
    display_name = 'Time Flies'

    _attack = 2
    _health = 2
    _level = 4
    _tribes = {Tribe.GOOD, Tribe.ANIMAL}

    @property
    def hand_aura(self):
        # Runs after the dead character's last breath (priority 0) and Other Hand of Vekna (-10).
        return Aura(event=TimeFliesFromHand, source=self, priority=-20)
