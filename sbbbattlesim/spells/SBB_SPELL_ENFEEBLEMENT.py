from sbbbattlesim import old_rules
from sbbbattlesim.action import Buff, Damage, ActionReason
from sbbbattlesim.spells import Spell


class SpellType(Spell):
    """
    "Give a random enemy -12/-12 this brawl."

    A debuff to both stats, max Health included: a heal doesn't give the Health back, a copy takes the loss along, and
    a Last Breath that reads "my Health" reads the lowered one (a golden Good Boy 17/23 Shrivelled to 5/11 gives
    +10/+22). The game used to count the -12 Health as damage taken (`0/19(-12)`), so that max Health stayed; its
    developers called that a bug and fixed it (reported 2026-12-30, their example above; no log has one yet). Fights
    from before the fix replay with old_rules.SHRIVEL_IS_DAMAGE.
    """
    display_name = 'Shrivel'
    _level = 5
    cost = 2

    def cast(self, target: 'Character' = None, *args, **kwargs):
        valid_targets = self.player.opponent.valid_characters()
        if valid_targets:
            target = self.player.rng.choice(valid_targets)
            if old_rules.SHRIVEL_IS_DAMAGE in self.player.old_rules:
                self._cast_as_damage(target, *args, **kwargs)
                return
            Buff(
                targets=[target],
                reason=ActionReason.SHRIVEL,
                source=self,
                attack=-12,
                health=-12,
                temp=False,
                *args, **kwargs
            ).resolve()

    def _cast_as_damage(self, target, *args, **kwargs):
        action = Damage(damage=0, targets=[target], reason=ActionReason.SHRIVEL, source=self, attack=-12, temp=False,
                        *args, **kwargs).execute()
        target._damage += 12
        if target.health <= 0:
            target.dead = True
        action.resolve()
