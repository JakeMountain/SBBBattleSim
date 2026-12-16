from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath, OnSetup
from sbbbattlesim.exceptions import SBBBSCrocException
from sbbbattlesim.start_of_brawl import Setup
from sbbbattlesim.utils import Tribe


class CaptainCrocLastBreath(OnDeath):
    """
    "Last Breath: Summon the character I swallowed" (golden: "all the characters I've swallowed").

    What a Croc holds comes out with its own stats, as any summon does (TO-035): the side's auras, and the card's own
    aura (Scion of the Storm's spells, Crafty's treasures), are worked out again as it arrives. It goes through the
    usual summon: into the Croc's slot, then the spawn order from there (TO-021). A golden Croc's come out in the
    order they were swallowed (three played golden Crocs). A Croc it holds (Croc Bait cast twice) comes out as a Croc,
    and gives back what it holds when it dies in turn. Each trigger summons new characters, so a Last Breath that
    plays twice summons them twice.
    """
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        croc = self.manager
        swallowed = croc.swallowed if croc.golden else croc.swallowed[:1]
        characters = [croc.make(data) for data in swallowed]
        if characters:
            croc.player.summon(croc.position, characters)


class CrocOwnStatsOnSetup(OnSetup):
    """
    A swallowed character is given with the stats its board showed when it was swallowed. Those included what that
    board's auras and the card's own aura gave it, which it doesn't keep: they are lent again when it comes out. So
    once the side's auras are in place, the Croc takes them away (they stand in for the auras at the time of the
    swallow: a Croc is usually made on the board it fights with). The card's own aura is taken away as it was then:
    a Scion of the Storm's at the spell count when it was swallowed (`spells_cast` in its input), so it comes out
    with the spells cast since added.
    """

    def handle(self, stack, *args, **kwargs):
        self.source.work_out_own_stats()


class CharacterType(Character):
    """
    Captain Croc, made by the spell Croc Bait out of the character it swallows. What it swallowed is not on the
    board, so it is given as `swallowed`: a list of characters in the simulator's input format, with the stats the
    board showed when it was swallowed, and `spells_cast`, the spell count then, where the tracker knows it. The
    tracker follows each of its player's Crocs from the Croc Bait cast, or learns one from a fight where it came out:
    those stats are already its own, and say so (`'own_stats': True` on the character). A golden Croc (three
    combined, or one upgraded) holds what all of them swallowed.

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
        if not all(data.get('own_stats') for data in self.swallowed):
            self.player.register(CrocOwnStatsOnSetup, source=self, priority=Setup.SWALLOWED, board_only=True)

    def make(self, data: dict) -> Character:
        """A new character from one of the `swallowed` dicts, in this Croc's slot."""
        data = {key: value for key, value in data.items() if key not in ('spells_cast', 'own_stats')}
        return character_registry[data['id']](player=self.player, **dict(data, position=self.position))

    def work_out_own_stats(self):
        """Take away from each swallowed character what auras gave it on the board it was swallowed from (see
        CrocOwnStatsOnSetup). Once: a copy of the Croc takes the result along. A Croc inside (Croc Bait cast twice,
        by Wand of Weirding) only arrives after setup, so what it holds is worked out here too."""
        for data in self.swallowed:
            self._own_stats(data)

    def _own_stats(self, data: dict):
        for inside in data.get('swallowed') or ():
            self._own_stats(inside)
        if data.get('own_stats'):
            return
        char = self.make(data)
        lent_attack, lent_health = self.player.aura_stats(char)
        own_attack, own_health = char.own_aura_stats(spells_cast=data.get('spells_cast'))
        data['attack'] = max(data['attack'] - lent_attack - own_attack, 0)
        data['health'] = max(data['health'] - lent_health - own_health, 1)
        data['own_stats'] = True

    @classmethod
    def new(cls, player, position, golden):
        """A new Croc, made by a card rather than by Croc Bait (a copy of the card, not of a Croc): nothing in it."""
        return cls(player=player, position=position, golden=golden, attack=cls._attack * (2 if golden else 1),
                   health=cls._health * (2 if golden else 1), tribes=cls._tribes, cost=cls._level, swallowed=[])

    def copy_arguments(self) -> dict:
        """A copy of this Croc (Reduplicator, Phoenix Feather) holds what it holds (hypothesis: no log yet)."""
        return dict(super().copy_arguments(), swallowed=self.swallowed)
