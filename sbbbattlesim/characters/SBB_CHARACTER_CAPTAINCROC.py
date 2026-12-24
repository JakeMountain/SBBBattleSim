import copy

from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.exceptions import SBBBSCrocException
from sbbbattlesim.utils import Tribe


class SwallowedCard:
    """
    A character a Croc swallowed. It is one card however many Crocs refer to it: the Croc it is in, and every copy
    made of that Croc in the fight (Southern Siren). The card keeps the stats that last; what it was given for this
    brawl only (Blaze of Glory) is known to the Croc it is in, not to the copies. So from the Croc it comes out with
    both, and from a copy with the lasting stats alone, as they are by then: what the character gained permanently
    since it came out of its Croc is the card's too (`gain`, from any action marked `permanent`).
    Evidence, one fight (Player.log 2026-12-23, fight 30): a Darkwood Creeper of 16/13 and Blaze of Glory's +10 Attack
    came out of its Croc 26/13, survived a hit (+1 Attack permanently), and then came out 17/13 of both copies a golden
    Southern Siren had made of the Croc before that.
    """

    def __init__(self, data: dict):
        self.data = {key: value for key, value in data.items()
                     if key not in ('attack', 'health', 'this_brawl', 'swallowed')}
        # What a Croc inside holds in turn (Croc Bait cast twice): cards too, the same ones once that Croc comes out.
        self.inside = [SwallowedCard(card) for card in data['swallowed']] if 'swallowed' in data else None
        self.this_brawl = tuple(data.get('this_brawl') or (0, 0))
        self.lasting = [data['attack'] - self.this_brawl[0], data['health'] - self.this_brawl[1]]
        self.is_mine = True  # whether what comes out is the card itself, and not another one like it

    def for_a_copy(self) -> 'SwallowedCard':
        """The same card, as a copy of its Croc refers to it."""
        card = copy.copy(self)  # (`lasting` is shared)
        card.this_brawl, card.is_mine = (0, 0), False
        card.inside = self.inside and [inside.for_a_copy() for inside in self.inside]
        return card

    def gain(self, attack: int, health: int):
        self.lasting[0] += attack
        self.lasting[1] += health

    def summon_for(self, croc: Character) -> Character:
        """A new character of this card, for the side and in the slot of the Croc it comes out of."""
        stats = {'attack': self.lasting[0] + self.this_brawl[0], 'health': self.lasting[1] + self.this_brawl[1]}
        holds = {} if self.inside is None else {'swallowed': self.inside}
        char = character_registry[self.data['id']](player=croc.player, **{**self.data, **stats, **holds,
                                                                          'position': croc.position})
        if self.is_mine:
            char.card = self
        return char


class CaptainCrocLastBreath(OnDeath):
    """
    "Last Breath: Summon the character I swallowed" (golden: "all the characters I've swallowed").

    What a Croc holds comes out with its own stats, as any summon does (TO-035): the side's auras, and the card's own
    aura (Scion of the Storm's spells, Crafty's treasures), are worked out as it arrives. It goes through the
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
        characters = [card.summon_for(croc) for card in swallowed]
        if characters:
            croc.player.summon(croc.position, characters)


class CharacterType(Character):
    """
    Captain Croc, made by the spell Croc Bait out of the character it swallows. What it swallowed is not on the
    board, so it is given as `swallowed`: a list of characters in the simulator's input format, with their own stats
    (what the board they were swallowed from lent them is not in those: simulate.own_stats works them out from that
    board), and `this_brawl`: [attack, health], the part of them that is for this brawl only, if any. The tracker
    follows each of its player's Crocs from the Croc Bait cast, or learns one from a fight where it came out. A golden
    Croc (three combined, or one upgraded) holds what all of them swallowed.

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
        self.swallowed = [card if isinstance(card, SwallowedCard) else SwallowedCard(card) for card in swallowed]
        self.register(CaptainCrocLastBreath)

    @classmethod
    def new(cls, player, position, golden, **kwargs):
        """A new Croc, made by a card rather than by Croc Bait (a copy of the card, not of a Croc): nothing in it."""
        return super().new(player, position, golden, **{'swallowed': [], **kwargs})

    def carried_by_a_copy(self) -> dict:
        return dict(super().carried_by_a_copy(), swallowed=[card.for_a_copy() for card in self.swallowed])
