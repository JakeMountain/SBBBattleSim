from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe


class PapaBearOnDeath(OnDeath):
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        # The Mama Bear's own stats (6/6, golden 12/12) come from her card.
        mama = character_registry['SBB_CHARACTER_MAMABEAR'].new(
            self.manager.player, self.manager.position, golden=self.manager.golden)
        # What a golden Papa summons is the card data's Regular-flag "Mama Bear (golden stats)" row: golden stats, but a Regular
        # (not golden) character, as the simulator has always built it. Whether the game flags her golden is unknown
        # (hypothesis: not); the flag only matters to things that look at golden characters.
        mama.golden = False
        self.manager.player.summon(self.manager.position, [mama])


class CharacterType(Character):
    display_name = 'Papa Bear'
    last_breath = True

    _attack = 4
    _health = 4
    _level = 1
    _tribes = {Tribe.ANIMAL, Tribe.GOOD}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(PapaBearOnDeath)
