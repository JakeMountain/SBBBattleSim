import logging

from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDamagedAndSurvived
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class TrojanDonkeySummon(OnDamagedAndSurvived):
    def handle(self, *args, **kwargs):
        level = self.manager.player.level
        if self.manager.golden:
            valid_summons = character_registry.pool(
                ('TROJANDONKEY', True, level),
                lambda char: char._level == level and char.id != "SBB_CHARACTER_TROJANDONKEY")
        else:
            valid_summons = character_registry.pool(('TROJANDONKEY', False, level), lambda char: char._level <= level)
        if valid_summons:
            _summon = self.manager.player.rng.choice(valid_summons)
            summon = _summon.new(
                player=self.manager.player,
                position=self.manager.position,
                golden=False
            )
            self.manager.player.summon(self.manager.position, [summon])


class CharacterType(Character):
    display_name = 'Trojan Donkey'

    _attack = 2
    _health = 6
    _level = 3
    _tribes = {Tribe.ANIMAL, Tribe.GOOD}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.register(TrojanDonkeySummon)
