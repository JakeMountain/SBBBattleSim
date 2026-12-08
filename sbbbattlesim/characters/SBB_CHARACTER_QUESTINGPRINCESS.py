from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnAttackAndKill
from sbbbattlesim.utils import Tribe


class BravePrincessSlay(OnAttackAndKill):
    recorded = True  # read by a stat
    slay = True

    def handle(self, killed_character, *args, **kwargs):
        # (this asked whether the character was in combat_records, a list of Records: always true, and a scan of
        # thousands of records on every trigger. A completed quest kept counting and was added again each time.)
        if self.source not in self.manager.player.completed_quests:
            self.manager.quest_counter -= 1
            if self.manager.quest_counter <= 0 :
                self.manager.player.completed_quests.append(self.source)
                # self.manager.unregister(self)


class CharacterType(Character):
    display_name = 'Brave Princess'
    quest = True

    _attack = 5
    _health = 3
    _level = 3
    _tribes = {Tribe.GOOD, Tribe.ROYAL}
    _quest_counter = 3

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.golden:
            self.register(BravePrincessSlay)
