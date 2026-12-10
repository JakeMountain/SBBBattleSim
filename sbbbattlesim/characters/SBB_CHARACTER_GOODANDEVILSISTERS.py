import logging

from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnSummon
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class FairyBuffOnSummon(OnSummon):
    """
    "I have the Attack of your strongest Evil character and the Health of your healthiest Good character", taken from
    the board as it is when I'm summoned: those replace my own 1/1, and what else I got stays. In the log, Wombats in
    Disguise (16/13) summoned me 17/14 (1/1 and its stats); then the strongest Evil, Three Big Pigs with 16 Attack,
    made the 1 a 16, and Three of Swords added its 3: 35/14 (no Good character was left, so the Health stayed).
    """

    def handle(self, summoned_characters, stack, *args, **kwargs):
        if not self.source in summoned_characters:
            return

        player = self.source.player
        evil = [char.attack for char in player.valid_characters(_lambda=lambda char: Tribe.EVIL in char.tribes)]
        good = [char.health for char in player.valid_characters(_lambda=lambda char: Tribe.GOOD in char.tribes)]
        multiplier = 2 if self.source.golden else 1
        printed_attack, printed_health = CharacterType._attack * multiplier, CharacterType._health * multiplier
        attack = max(evil) * multiplier - printed_attack if evil and max(evil) > 0 else 0
        health = max(good) * multiplier - printed_health if good and max(good) > 0 else 0
        # TODO: test coming out of croc
        Buff(reason=ActionReason.SHOULDER_FAIRY_BUFF, source=self.source, targets=[self.source],
             attack=attack, health=health, temp=False).resolve()


class CharacterType(Character):
    display_name = 'Shoulder Faeries'

    _attack = 1
    _health = 1
    _level = 5
    _tribes = {Tribe.FAIRY}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.player.register(FairyBuffOnSummon, source=self, priority=-16, board_only=True)

