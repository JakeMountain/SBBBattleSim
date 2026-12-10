from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.exceptions import SBBBSCrocException
from sbbbattlesim.utils import Tribe


class CaptainCrocLastBreath(OnDeath):
    """
    "Last Breath: Summon the character I swallowed" (golden: "all the characters I've swallowed").

    The swallowed characters arrive as they were swallowed (the stats the log shows them with when they come out,
    which are their own: the side's auras and supports are lent to them on arrival, as with any summon), through
    the usual summon: into the Croc's slot, then the spawn order from there (TO-021). A golden Croc's come out in
    the order they were swallowed (TO-034, hypothesis). Each trigger summons new characters, so a Last Breath that
    plays twice summons them twice.
    """
    last_breath = True

    def handle(self, stack, reason, *args, **kwargs):
        croc = self.manager
        swallowed = croc.swallowed if croc.golden else croc.swallowed[:1]
        characters = [character_registry[data['id']](player=croc.player, **dict(data, position=croc.position))
                      for data in swallowed]
        if characters:
            croc.player.summon(croc.position, characters)


class CharacterType(Character):
    """
    Captain Croc, made by the spell Croc Bait out of the character it swallows. What it swallowed is not on the
    board, so it is given as `swallowed`: a list of characters in the simulator's input format (the tracker follows
    each of its player's Crocs from the Croc Bait cast, or learns one from a fight where it came out). A golden Croc
    (three Crocs combined, or one upgraded) holds what all of them swallowed.

    `swallowed=None` means it isn't known what this Croc holds, and the fight can't be simulated: that raises
    SBBBSCrocException, which the tracker shows rather than odds that would leave out the summon.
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
        self.swallowed = [dict(data) for data in swallowed]
        self.register(CaptainCrocLastBreath)

    @classmethod
    def new(cls, player, position, golden):
        """A new Croc, made by a card rather than by Croc Bait (a copy of the card, not of a Croc): nothing in it."""
        return cls(player=player, position=position, golden=golden, attack=cls._attack * (2 if golden else 1),
                   health=cls._health * (2 if golden else 1), tribes=cls._tribes, cost=cls._level, swallowed=[])

    def copy_arguments(self) -> dict:
        """A copy of this Croc (Reduplicator, Phoenix Feather) holds what it holds (hypothesis: no log yet)."""
        return dict(super().copy_arguments(), swallowed=self.swallowed)
