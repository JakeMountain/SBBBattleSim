import logging

from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDamagedAndSurvived
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class TrojanDonkeySummon(OnDamagedAndSurvived):
    def handle(self, action=None, *args, **kwargs):
        level = self.manager.player.level
        if self.manager.golden:
            valid_summons = character_registry.pool(
                ('TROJANDONKEY', True, level),
                lambda char: char._level == level and char.id != "SBB_CHARACTER_TROJANDONKEY")
        else:
            valid_summons = character_registry.pool(('TROJANDONKEY', False, level), lambda char: char._level <= level)
        if not valid_summons:
            return
        _summon = self.manager.player.rng.choice(valid_summons)

        def summon():
            if self.manager.dead:
                return
            self.manager.player.summon(self.manager.position, [_summon.new(
                player=self.manager.player,
                position=self.manager.position,
                golden=False
            )])

        # When one effect hurts several characters (Falling Stars, Ring of Meteors) the summon comes after the
        # deaths ("stars -> units die -> donkey ability"), so that a slot they freed can take it. A fight's damage hurts
        # one character, so the only death in it is the other fighter's, which the game plays after the summon.
        if action is None or len(action.targets) <= 1:
            summon()
        else:
            action.after_resolve(summon)


class CharacterType(Character):
    display_name = 'Trojan Donkey'

    _attack = 2
    _health = 6
    _level = 3
    _tribes = {Tribe.ANIMAL, Tribe.GOOD}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.register(TrojanDonkeySummon)
