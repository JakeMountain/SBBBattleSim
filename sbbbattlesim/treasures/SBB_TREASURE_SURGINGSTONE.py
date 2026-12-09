from sbbbattlesim.action import Buff, Aura, ActionReason
from sbbbattlesim.treasures import Treasure


class TreasureType(Treasure):
    """Three of Swords: "Your characters have +3 Attack." (This id was Ring of Rage, +3 Attack for the character in
    slot 1, before the card changed.) Like any aura, the starting board's stats include it already, and the characters
    summoned or transformed during the brawl get it: a Statue from Medusa, Sheep from Princess Peep."""
    display_name = 'Three of Swords'
    aura = True

    _level = 4

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        stats = 3 * (self.multiplier + 1)
        self.aura = Aura(reason=ActionReason.RING_OF_RAGE, source=self, attack=stats)
