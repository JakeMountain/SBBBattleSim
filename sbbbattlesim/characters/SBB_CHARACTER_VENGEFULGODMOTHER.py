from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnDamagedAndSurvived
from sbbbattlesim.utils import Tribe


class NutCrackerOnDamageAndSurvive(OnDamagedAndSurvived):
    recorded = True  # read by a stat
    def handle(self, stack, reason, *args, **kwargs):
        # (this asked whether the character was in combat_records, a list of Records: always true, and a scan of
        # thousands of records on every trigger. A completed quest kept counting and was added again each time.)
        if self.source not in self.manager.player.completed_quests:
            self.manager.quest_counter -= 1
            if self.manager.quest_counter <= 0:
                self.manager.player.completed_quests.append(self.source)
                self.manager.unregister(self)


class CharacterType(Character):
    display_name = 'Nutcracker'
    quest = True

    _attack = 4
    _health = 10
    _level = 4
    _tribes = {Tribe.GOOD, Tribe.ROYAL, Tribe.TREANT}
    _quest_counter = 4

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.golden:
            self.register(NutCrackerOnDamageAndSurvive)

