from sbbbattlesim.events import OnAttackAndKill

from sbbbattlesim.action import Buff, Aura, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.treasures import Treasure
from sbbbattlesim.utils import Tribe


def _throne_tribe_add(char: Character):
    if Tribe.ROYAL in char.tribes:
        char.tribes.add(Tribe.MONSTER)

class CursedThroneOnAttackAndKill(OnAttackAndKill):
    slay = True

    def handle(self, killed_character, stack, *args, **kwargs):
        stats = 2 if self.source.multiplier else 1
        Buff(reason=ActionReason.AURA_BUFF, source=self.source, targets=[self.manager], attack=stats,
             health=stats,
             stack=stack).resolve()

# (A player-level OnSpawn handler re-applied Cloak of the Assassin to Royals. OnSpawn only fires on characters, so it
# never ran, and it would have crashed. It isn't needed: Cloak's aura (priority -999) runs after this one (100),
# when the Royals already have their Slay.)
class TreasureType(Treasure):
    display_name = 'Cursed Throne'
    aura = True

    _level = 2

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(reason=ActionReason.CURSED_THRONE, source=self, event=CursedThroneOnAttackAndKill,
                         priority=100, _lambda=lambda char: Tribe.ROYAL in char.tribes, _action=_throne_tribe_add)
