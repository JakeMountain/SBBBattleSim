from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnDamagedAndSurvived
from sbbbattlesim.utils import Tribe


class NutCrackerOnDamageAndSurvive(OnDamagedAndSurvived):
    recorded = True  # read by a stat
    def handle(self, stack, reason, *args, **kwargs):
        self.manager.progress_quest(1)  # (a completed quest stops counting there)
        if self.manager in self.manager.player.completed_quests:
            self.manager.unregister(self)  # (so the stat counts the 4 hits the quest took)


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
        if self.quest_active:
            self.register(NutCrackerOnDamageAndSurvive)

