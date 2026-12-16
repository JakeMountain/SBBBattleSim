import logging

from sbbbattlesim.action import Aura, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class CourtWizardOnDeathBuff(OnDeath):
    last_breath = False

    def handle(self, stack, reason=None, *args, **kwargs):
        # "attacked and killed": the Royal is one of those being attacked right now, the target or a character the
        # attack also damages (Doombreath's splash: its Wizard-and-Good-Boy double kill brought two bonus attacks,
        # Player.log 2026-12-16 round 16). Whatever finishes it off counts (the attacker's damage, or a buff rolling
        # back after its damage landed), and the bonus attack waits until the attack and everything it set off (slay,
        # other deaths) has played out.
        player = self.manager.player
        if self.manager in player.attacked_characters and player.is_on_board(self.source):
            player.bonus_attacks.append(self.source)


class CharacterType(Character):
    display_name = 'Court Wizard'
    aura = True

    ranged = True

    _attack = 4
    _health = 2
    _level = 4
    _tribes = {Tribe.GOOD, Tribe.MAGE}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(event=CourtWizardOnDeathBuff, reason=ActionReason.AURA_BUFF, source=self, priority=90,
                         _lambda=lambda char: Tribe.ROYAL in char.tribes)
