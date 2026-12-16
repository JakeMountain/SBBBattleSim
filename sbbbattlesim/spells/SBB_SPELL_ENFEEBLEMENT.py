from sbbbattlesim.action import Damage, ActionReason
from sbbbattlesim.spells import Spell


class SpellType(Spell):
    """
    "Give a random enemy -12/-12 this brawl."

    The game takes the -12 Attack off the character's stats and the -12 Health off its *current* Health: the log
    shows it as damage taken (`0/19(-12)`, every Shrivel in the logs, 40-odd), with no damage dealt (no
    `ActionDealDamage` line). So its max Health stays, and a copy that ignores damage (Southern Siren's, `own_stats`)
    keeps the -12 Attack but not the -12 Health: a golden Cupid 7/31 Shrivelled to 0/19 was copied with 20 Health,
    its 31 less the 11 its side lent it (game.log 2026-12-14 fight 11). A heal can give the Health back.
    Hypothesis: as no damage is dealt, nothing that answers damage (survived damage, Soltak's protection) sees it.
    """
    display_name = 'Shrivel'
    _level = 5
    cost = 2

    def cast(self, target: 'Character' = None, *args, **kwargs):
        valid_targets = self.player.opponent.valid_characters()
        if valid_targets:
            target = self.player.rng.choice(valid_targets)
            action = Damage(
                damage=0,
                targets=[target],
                reason=ActionReason.SHRIVEL,
                source=self,
                attack=-12,
                temp=False,
                *args, **kwargs
            ).execute()
            target._damage += 12
            if target.health <= 0:
                target.dead = True
            action.resolve()
