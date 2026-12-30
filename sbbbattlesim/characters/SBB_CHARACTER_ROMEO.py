from sbbbattlesim import old_rules
from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath, OnSummon
from sbbbattlesim.utils import Tribe

JULIET_ID = 'SBB_CHARACTER_JULIET'


class RomeoOnSummon(OnSummon):
    def handle(self, summoned_characters, stack, *args, **kwargs):
        for char in summoned_characters:
            if char is self.kwargs['juliet']:
                modifier = 14 if self.source.golden else 7
                Buff(reason=ActionReason.ROMEO_BUFF, source=self.source, targets=[char],
                     attack=modifier, health=modifier, temp=False).resolve()

        self.manager.unregister(self)


class RomeoLastBreath(OnDeath):
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        dead_juliets = [j for j in self.manager.player.graveyard if j.id == JULIET_ID]
        dying_juliets = [j for j in self.manager.player.characters.values() if j is not None and j.id == JULIET_ID and j.dead]

        dead_juliets.extend(dying_juliets)

        if dead_juliets:
            juliet = max(dead_juliets, key=lambda juliet: (juliet.attack, juliet.health))

            # With her own stats, as any copy of a character: what the board lent her when she died is lent again to
            # where she stands now. (Until December 2026 the game kept it as well: TO-045.)
            if old_rules.JULIET_KEEPS_LENT in self.manager.player.old_rules:
                new_juliet = character_registry[juliet.id](
                    attack=juliet._base_attack, health=juliet._base_health, tribes=juliet.tribes,
                    golden=juliet.golden, position=self.source.position, cost=juliet.cost, player=juliet.player)
            else:
                new_juliet = juliet.own_copy(juliet.player, self.source.position)
            new_juliet._base_health = max(new_juliet._base_health, 1)

            self.manager.player.register(RomeoOnSummon, source=self.source, juliet=new_juliet,
                                           board_only=False)  # (Romeo has died: Juliet's buff waits for her)
            self.manager.player.summon(self.source.position, [new_juliet])


class CharacterType(Character):
    display_name = 'Romeo'
    last_breath = True

    _attack = 5
    _health = 3
    _level = 3
    _tribes = {Tribe.GOOD, Tribe.ROYAL}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(RomeoLastBreath, source=self)
