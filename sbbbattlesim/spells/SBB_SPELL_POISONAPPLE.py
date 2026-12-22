from sbbbattlesim.action import ActionReason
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
            target.reduce_health_to_one(self, ActionReason.POISON_APPLE, stack=kwargs.get('stack'), for_the_brawl=True)
