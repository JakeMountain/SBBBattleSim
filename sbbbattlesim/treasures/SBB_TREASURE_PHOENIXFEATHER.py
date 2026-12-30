from sbbbattlesim.action import Aura
from sbbbattlesim.events import OnDeath
from sbbbattlesim.treasures import Treasure
import copy


class PhoenixFeatherOnDeath(OnDeath):
    """
    A return is the same character back at full health with the stats it died with, and its own "when I'm summoned"
    effects don't run again (`returned=True`; other cards react to it as to any summon: hypothesis, no log shows one).
    Evidence, Player.log 2026-12-09 fights 29 and 31: Shoulder Faeries died 77/92 and returned 77/92; died 92/85, back
    92/86 (the logged CreateCard shows its max health), not recomputed from the board.
    """
    last_breath = False

    def handle(self, stack, reason, *args, **kwargs):
        if self.source.triggered:
            return

        # "The first time your highest Attack character dies": what counts is the Attack at the moment it dies, and
        # that death uses the Feather up whether or not the character can come back. Humpty Dumpty ("can't be put
        # back together") takes itself out of the graveyard first, so nothing is summoned, and a later death of the
        # new highest-Attack character isn't returned either (Hatball Fork's ruling; no log shows it yet).
        all_characters = self.manager.player.valid_characters() + [self.manager]
        max_attack = max(all_characters, key=lambda x: x.attack).attack
        if self.manager.attack < max_attack:
            return
        self.source.claim_once()
        if self.manager not in self.manager.player.graveyard:
            return

        # What its death still sets off, its Last Breath first of all, plays with what it died with, not with what it
        # gains on coming back (Character.last_breath_stats)
        self.manager.died_with = (self.manager.attack, self.manager.max_health)
        self.manager._damage = 0
        self.manager.dead = False
        self.manager.has_attacked = False
        self.manager.player.graveyard.remove(self.manager)
        for char in self.manager.player.summon(self.manager.position, [self.manager], returned=True):
            char.stand_with_one_health()

        for _ in range(self.source.times() - 1):  # the extra copies Mimic/Collector give
            new_char = self.manager.copy()
            for char in self.manager.player.summon(self.manager.position, [new_char], returned=True):
                char.stand_with_one_health()


class TreasureType(Treasure):
    display_name = 'Phoenix Feather'
    aura = True

    _level = 6

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(event=PhoenixFeatherOnDeath, source=self, priority=1000)
