from sbbbattlesim.action import Aura
from sbbbattlesim.events import OnDeath, OnStart
from sbbbattlesim.start_of_brawl import StartOfBrawl
from sbbbattlesim.treasures import Treasure


class MirrorMirrorOnDeath(OnDeath):
    last_breath = False

    def handle(self, stack, reason, *args, **kwargs):
        copies = [
            self.manager.__class__(
                player=self.manager.player,
                position=self.manager.position,
                attack=1,
                health=1,
                golden=False,
                # A new 1/1 of the same card: the card's own tribes (class), not what this character had or was
                # lent (the board lends the copy its auras again). Test: test_mirror_mirror_evil_goddboy. Whether the
                # game copies a tribe the character got by itself (Beauty's Influence) is unknown (hypothesis).
                tribes=self.manager._tribes,
                cost=self.manager.cost,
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
