from sbbbattlesim.action import Aura
from sbbbattlesim.events import OnDeath, OnStart
from sbbbattlesim.start_of_brawl import StartOfBrawl
from sbbbattlesim.treasures import Treasure


class MirrorMirrorOnDeath(OnDeath):
    last_breath = False
    # "one of your starting characters": it still is one after a transform, and "a copy of it" is then a copy of what
    # it was turned into (starting characters Medusa turned to stone each left a 1/1 Statue)
    kept_through_transform = True

    def handle(self, stack, reason, *args, **kwargs):
        # A new 1/1 card of the same kind (`Character.new`): the card's own tribes (class `_tribes`), not what this
        # character had or was lent (the board lends the copy its auras again; test_mirror_mirror_evil_goddboy), and
        # what the player's "everywhere" effects give a new card of its tribes (a Monster's copy came out 7/1 after
        # six Chupacabra slays: test_a_new_card_comes_with_its_players_everywhere_bonus). Whether the game copies a
        # tribe the character got by itself (Beauty's Influence) is unknown (hypothesis).
        copies = [
            self.manager.__class__.new(
                player=self.manager.player,
                position=self.manager.position,
                golden=False,
                attack=1,
                health=1,
                cost=self.manager.cost,
                quest_counter=0,
            ) for _ in range(self.source.times())
        ]

        self.manager.player.summon(self.manager.position, copies)


class MirrorMirrorOnStart(OnStart):
    def handle(self, *args, **kwargs):
        for char in self.source.player.valid_characters(_lambda=lambda char: char.position in (1, 2, 3, 4)):
            char.register(MirrorMirrorOnDeath, source=self.source, priority=999)


class TreasureType(Treasure):
    display_name = 'Mirror Mirror'
    aura = True
    _level = 7

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.player.register(MirrorMirrorOnStart, source=self, priority=StartOfBrawl.ORDINARY)
