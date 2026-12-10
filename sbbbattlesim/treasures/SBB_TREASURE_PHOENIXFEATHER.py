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
        if not self.source.triggered and self.manager in self.manager.player.graveyard:

            all_characters = self.manager.player.valid_characters() + [self.manager]
            max_attack = max(all_characters, key=lambda x: x.attack).attack
            if self.manager.attack >= max_attack:
                self.source.claim_once()
                
                self.manager._damage = 0
                self.manager.dead = False
                self.manager.has_attacked = False
                self.manager.player.graveyard.remove(self.manager)
                self.manager.player.summon(self.manager.position, [self.manager], returned=True)

                for _ in range(self.source.times() - 1):  # the extra copies Mimic/Collector give
                    new_char = self.manager.copy()
                    self.manager.player.summon(self.manager.position, [new_char], returned=True)




class TreasureType(Treasure):
    display_name = 'Phoenix Feather'
    aura = True

    _level = 6

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(event=PhoenixFeatherOnDeath, source=self, priority=1000)
