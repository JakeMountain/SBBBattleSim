import logging

from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnBuff
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class DoublyOnBuff(OnBuff):
    """
    "Double bonuses to my Attack and Health" (golden Triply: triple). The game multiplies every amount given to its
    Attack or Health, whatever its duration and whichever its sign: an enemy Robin Wood's -7 took a Dubly from 52/72
    to 38/72 (Player.log 2026-12-24 fight 35), though the card says "bonuses" and Hatball that debuffs aren't doubled.
    When a bonus ends the multiplied share goes with it (`takes_back`: current health is kept like for any ended
    bonus, Player.log 2026-12-09 fight 23). A stat reduced *to* a number (`sets`) is that number.
    """
    def handle(self, reason, stack, attack, health, takes_back=False, sets=False, *args, **kwargs):
        if reason in [ActionReason.DOUBLEY_BUFF, ActionReason.SINGINGSWORD_BUFF]:
            return
        if sets or not (attack or health):
            return
        golden_multiplier = 2 if self.source.golden else 1
        Buff(reason=ActionReason.DOUBLEY_BUFF, source=self.source, targets=[self.source],
             attack=attack * golden_multiplier, health=health * golden_multiplier, takes_back=takes_back, stack=stack).resolve()


# aka doubly
class CharacterType(Character):
    display_name = 'Dubly'

    _attack = 2
    _health = 2
    _level = 3
    _tribes = {Tribe.DWARF}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(DoublyOnBuff, priority=9999)
