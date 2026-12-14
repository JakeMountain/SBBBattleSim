from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe


class WombatsInDisguiseOnDeath(OnDeath):
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        # "Summon a random character": never a Quest character or another Wombats (Hatball Fork's ruling; 0 Quest
        # characters in 36 logged Wombats summons, where ~2.3 were expected otherwise). Not every random summon
        # leaves Quest characters out: The Great Pumpkin has summoned Princess Wight, so this is Wombats' own pool.
        level = self.manager.player.level
        valid_summons = character_registry.pool(
            ('WOMBATSINDISGUISE', level),
            lambda char: char._level <= level and char.id != "SBB_CHARACTER_WOMBATSINDISGUISE" and not char.quest)

        def buff(summon):  # (only once there is room for it)
            attack_buff = self.source.attack * (2 if self.source.golden else 1)
            health_buff = self.source.max_health * (2 if self.source.golden else 1)
            Buff(reason=ActionReason.WOMBATS_IN_DISGUISE_BUFF, source=self.source,
                 attack=attack_buff, health=health_buff, temp=False).execute(summon)

        self.manager.player.summon_random(self.manager.position, valid_summons, golden=self.manager.golden,
                                          prepare=buff)


class CharacterType(Character):
    display_name = 'Wombats In Disguise'

    _attack = 6
    _health = 6
    _level = 5
    _tribes = {Tribe.ANIMAL}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(WombatsInDisguiseOnDeath, priority=410)  # faster than coin of charon
