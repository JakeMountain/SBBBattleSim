from sbbbattlesim.action import Aura
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe


class TimeFliesFromHand(OnDeath):
    """When one of your characters dies, summon me from your hand.

    Every Time Flies in the hand (this event's source is one of them) answers the same death, for as long as there is
    a free slot anywhere on the board: in the order of the hand, each into the first free slot in the usual spawn
    order from the dead character's, after that character's own Last Breath summons. One that finds no room stays in
    the hand and answers the next death (TO-042).
    """
    last_breath = False
    summons_from_hand = True
    # Before the Last Breaths that don't summon, on both sides: Good Boy's buff and the other side's Wretched Mummy
    # reached the Time Flies its death brought out (TO-022).
    arrives_before_other_last_breaths = True

    def hand_summon_pending(self):
        return self.source in self.manager.player.hand

    def handle(self, stack, reason, *args, **kwargs):
        self.manager.player.summon_from_hand(self.manager.position, self.source)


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
