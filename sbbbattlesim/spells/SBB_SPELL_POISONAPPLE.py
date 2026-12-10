from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.spells import Spell
from sbbbattlesim.start_of_brawl import StartOfBrawl


class SpellType(Spell):
    display_name = 'Poison Apple'
    _level = 5
    cost = 2

    priority = StartOfBrawl.POISON_APPLE

    def cast(self, target: 'Character' = None, *args, **kwargs):
        valid_targets = self.player.opponent.valid_characters()
        if valid_targets:
            target = self.player.rng.choice(valid_targets)
            # "Reduce Health to 1": the target's *current* Health becomes 1, damage it has taken included (as
            # Rotten Appletree's does). Its max Health less 1 would kill a hurt character: a Monster Book casts this
            # mid-fight.
            Buff(reason=ActionReason.POISON_APPLE, source=self, targets=[target],
                 health=1 - target.health, temp=False, *args, **kwargs).resolve()
