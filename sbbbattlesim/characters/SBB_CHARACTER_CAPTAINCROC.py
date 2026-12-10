from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.exceptions import SBBBSCrocException
from sbbbattlesim.utils import Tribe


class CaptainCrocOnDeath(OnDeath):
    """Last Breath: summon the character I swallowed (golden: all the characters I've swallowed)."""
    last_breath = True

    def handle(self, stack, reason, *args, **kwargs):
        player = self.manager.player
        position = self.manager.position
        swallowed = self.manager.swallowed
        for card in (swallowed if self.manager.golden else swallowed[:1]):
            # (the swallowed card as the input gives it: id, stats, golden, tribes, cost)
            player.summon(position, [character_registry[card['id']](player=player, **{**card, 'position': position})])


class CharacterType(Character):
    """
    Captain Croc swallows a character in the shop, and the log never shows which: it appears only when the Last Breath
    summons it. A board that doesn't say what the Croc swallowed (`swallowed`: a list of character dicts, as in the
    simulator's input) can't be simulated, as before. The tracker learns it from the fight (fight_replay).
    """
    display_name = 'Captain Croc'
    last_breath = True

    _attack = 10
    _health = 10
    _level = 6
    _tribes = {Tribe.EVIL, Tribe.ANIMAL}

    def __init__(self, *args, swallowed=None, **kwargs):
        if swallowed is None:
            raise SBBBSCrocException
        super().__init__(*args, **kwargs)
        self.swallowed = list(swallowed)
        self.register(CaptainCrocOnDeath)
