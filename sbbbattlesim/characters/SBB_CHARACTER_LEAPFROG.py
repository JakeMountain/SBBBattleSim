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
    summons_from_hand = True
    # Before the Last Breaths that don't summon, on both sides: Good Boy's buff and the other side's Wretched Mummy
    # reached the Time Flies its death brought out (TO-022).
    arrives_before_other_last_breaths = True

    def _card(self):
        return next((char for char in self.manager.player.hand if char.id == CharacterType.id), None)

    def hand_summon_pending(self):
        return self._card() is not None

    def handle(self, stack, reason, *args, **kwargs):
        time_flies = self._card()
        if time_flies is not None:
            self.manager.player.summon_from_hand(self.manager.position, time_flies)


class CharacterType(Character):
    display_name = 'Time Flies'

    _attack = 2
    _health = 2
    _level = 4
    _tribes = {Tribe.ANIMAL}

    @property
    def hand_aura(self):
        # Runs after the dead character's last breath (priority 0) and Other Hand of Vekna (-10).
        return Aura(event=TimeFliesFromHand, source=self, priority=-20)
