from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe


class BabyBearOnDeath(OnDeath):
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        # A Papa Bear with the card's own stats (4/4, golden 8/8), and so its own Last Breath: the Mama Bear.
        papa_bear = character_registry['SBB_CHARACTER_PAPABEAR'].new(
            self.manager.player, self.manager.position, golden=self.manager.golden)
        self.manager.player.summon(self.manager.position, [papa_bear])


class CharacterType(Character):
    display_name = 'Baby Bear'
    last_breath = True

    _attack = 2
    _health = 2
    _level = 5
    _tribes = {Tribe.GOOD, Tribe.ANIMAL}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(BabyBearOnDeath)
