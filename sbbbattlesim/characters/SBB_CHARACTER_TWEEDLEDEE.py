import sbbbattlesim
from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe
from sbbbattlesim.action import Buff, ActionReason


class TweedleDeeLastBreath(OnDeath):
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        multiplier = 2 if self.manager.golden else 1
        health, attack = (stat * multiplier for stat in self.manager.last_breath_stats)  # (swapped: Dum is Dee turned round)
        tweedle_dum = character_registry['SBB_CHARACTER_TWEEDLEDUM'].new(self.manager.player, self.manager.position, golden=False)

        def buff(summon):
            Buff(reason=ActionReason.TWEEDLEDEE_BUFF, source=self.manager, attack=attack, health=health,
                 stack=stack).execute(summon)

        self.manager.player.summon(self.manager.position, [tweedle_dum], gift=buff)


class CharacterType(Character):
    display_name = 'Tweedle Dee'
    last_breath = True

    _attack = 10
    _health = 3
    _level = 5
    _tribes = {Tribe.DWARF}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(TweedleDeeLastBreath)
