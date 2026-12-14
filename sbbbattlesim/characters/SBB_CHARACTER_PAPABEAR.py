from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe


class PapaBearOnDeath(OnDeath):
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        mama_id, golden = self.manager.summoned_card(self.manager.golden)
        mama = character_registry[mama_id].new(self.manager.player, self.manager.position, golden=golden)
        self.manager.player.summon(self.manager.position, [mama])


class CharacterType(Character):
    """
    Papa Bear: "Last Breath: Summon a 6/6 Mama Bear" (golden: "a 12/12 Mama Bear").

    A golden summoner's token is not golden unless its text says "Upgraded" (The Great Pumpkin, Wombats in Disguise,
    Polywoggle do). The game has a Regular card with golden stats for each such token (the card data's
    `SBB_CHARACTER_<X>_GOLDEN` rows: Sheep, Cat, Evil Sheep, Big Pig, Papa Bear, Mama Bear), and the summoner makes
    that. No summoned Papa or Mama Bear in the logs has Flags:+G (53 Papas, 10 of them 8/8 from a golden Baby Bear;
    47 Mamas, 9 of them 12/12). The 8/8 Papa a golden Baby Bear summons is SBB_CHARACTER_PAPABEAR_GOLDEN, and its
    Mama is the 12/12 SBB_CHARACTER_MAMABEAR_GOLDEN (a Southern Siren's copy of that Papa summoned one: 2026-12-14,
    fight 10). A golden Papa from the shop has never died in a log: that its 12/12 Mama is the same Regular card is
    the card data's pattern, not seen (hypothesis).
    """
    display_name = 'Papa Bear'
    last_breath = True

    _attack = 4
    _health = 4
    _level = 1
    _tribes = {Tribe.ANIMAL, Tribe.GOOD}

    # golden -> (card id, Upgraded) of the Mama Bear this Papa summons
    _mama = {False: ('SBB_CHARACTER_MAMABEAR', False), True: ('SBB_CHARACTER_MAMABEAR_GOLDEN', False)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(PapaBearOnDeath)

    @classmethod
    def summoned_card(cls, golden: bool) -> tuple:
        return cls._mama[bool(golden)]
