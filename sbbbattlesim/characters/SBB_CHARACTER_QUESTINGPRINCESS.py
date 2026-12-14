from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnAttackAndKill
from sbbbattlesim.utils import Tribe


class BravePrincessSlay(OnAttackAndKill):
    """"Quest: I Slay 3 enemies." Her kill is a Slay ability whether or not she has a quest left (a golden one made by
    tripling has none): Bad Moon, Cloak of the Assassin and Baba Yaga see it all the same. Only the progress depends
    on the quest."""
    recorded = True  # read by a stat
    slay = True

    def handle(self, killed_character, *args, **kwargs):
        self.manager.progress_quest(1)  # (no-op without a quest still to complete)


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
        self.register(BravePrincessSlay)
