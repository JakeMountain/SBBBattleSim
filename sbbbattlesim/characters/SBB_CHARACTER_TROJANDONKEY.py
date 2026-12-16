import logging

from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDamagedAndSurvived
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class TrojanDonkeySummon(OnDamagedAndSurvived):
    def handle(self, action=None, *args, **kwargs):
        level = self.manager.player.level
        # No Quest characters: 63 logged Donkey summons drew none where about 4.4 were expected if they were in the
        # pool (a 1.3% chance). The card text doesn't say so and no ruling does either, so this is a hypothesis from
        # the logs (docs/combat-trigger-order.md, "Quest characters in random summons"). The Great Pumpkin's pool
        # does hold them (it summons Princess Wight), so this is per card, not the shared pool's rule.
        if self.manager.golden:
            valid_summons = character_registry.pool(
                ('TROJANDONKEY', True, level),
                lambda char: char._level == level and char.id != "SBB_CHARACTER_TROJANDONKEY" and not char.quest)
        else:
            valid_summons = character_registry.pool(
                ('TROJANDONKEY', False, level), lambda char: char._level <= level and not char.quest)
        if not valid_summons:
            return

        def summon():
            player = self.manager.player
            if not self.manager.dead:
                player.summon_random(self.manager.position, valid_summons)

        # The summon comes at once if there is room, in the middle of an effect that hurts several characters (Falling
        # Stars: a Baby Dragon arrived before the stars hit the next character). With no room it waits for the deaths
        # the hit caused and their Last Breaths, then takes a slot they left, if any is still free (TO-031). After an
        # attack's hit nothing on the Donkey's side has died, so waiting changes nothing there.
        if action is None or self.manager.player.has_room:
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
