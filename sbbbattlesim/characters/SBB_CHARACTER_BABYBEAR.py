from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe


class BabyBearOnDeath(OnDeath):
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        # "Summon a 4/4 Papa Bear" (golden: "a 8/8 Papa Bear"). Golden, it is the card data's Papa Bear with golden
        # stats, SBB_CHARACTER_PAPABEAR_GOLDEN: an 8/8 that is not Upgraded (no Flags:+G on any of 11 logged
        # creations), and whose own Last Breath summons the 12/12 Mama. See SBB_CHARACTER_PAPABEAR.summoned_card.
        papa_id = 'SBB_CHARACTER_PAPABEAR_GOLDEN' if self.manager.golden else 'SBB_CHARACTER_PAPABEAR'
        papa = character_registry[papa_id].new(self.manager.player, self.manager.position, golden=False)
        self.manager.player.summon(self.manager.position, [papa])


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
