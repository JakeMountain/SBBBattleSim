import logging

from sbbbattlesim.action import Aura, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class CourtWizardOnDeathBuff(OnDeath):
    last_breath = False

    def handle(self, stack, reason=None, *args, **kwargs):
        # "attacked and killed": the Royal is the one being attacked right now. Whatever finishes it off counts (the
        # attacker's damage, or a buff rolling back after its damage landed), and the bonus attack waits until the
        # attack and everything it set off (slay, other deaths) has played out.
        player = self.manager.player
        if self.manager is player.attacked_character and player.is_on_board(self.source):
            player.bonus_attacks.append((self.source, self.source.position))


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
