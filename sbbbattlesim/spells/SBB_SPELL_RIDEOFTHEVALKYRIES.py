from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.spells import Spell


class SpellType(Spell):
    display_name = 'Ride of the Valkyries'
    _level = 4
    cost = 2
    acts_in_the_shop = True  # "Give your characters +4 Attack this brawl": on the board shown (2026-12-16 #6, #26, #15)

    def cast(self, target: 'Character' = None, *args, **kwargs):
        Buff(reason=ActionReason.RIDE_OF_THE_VALKYRIES, source=self, targets=self.player.valid_characters(),
             attack=4, temp=False, *args, **kwargs).resolve()
