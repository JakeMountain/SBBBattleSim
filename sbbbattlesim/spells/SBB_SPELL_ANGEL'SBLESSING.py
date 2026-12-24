from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.spells import Spell


class SpellType(Spell):
    display_name = 'Blessing of Athena'
    _level = 4
    cost = 3
    acts_in_the_shop = True  # "Give your characters +1/+1 permanently" (a played fight: the board had it, 2026-12-09 #32)

    def cast(self, target: 'Character' = None, *args, **kwargs):
        Buff(reason=ActionReason.BLESSING_OF_ATHENA, source=self, attack=1, health=1, temp=False, permanent=True,
             *args, **kwargs).execute(*self.player.valid_characters()).resolve()
