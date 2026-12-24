import logging

from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class PrincessPeaLastBreath(OnDeath):
    last_breath = True

    def handle(self, stack, reason, *args, **kwargs):
        chars = {action.source for action in self.manager._action_history if action.reason == ActionReason.SUPPORT_BUFF}
        if not chars:
            return

        golden_multiplier = 2 if self.manager.golden else 1
        attack, health = self.manager.last_breath_stats
        Buff(reason=ActionReason.PRINCESS_PEA_BUFF, source=self.manager, targets=[*chars],
             attack=attack * golden_multiplier, health=health * golden_multiplier,
             stack=stack).execute()


class CharacterType(Character):
    """
    "I get double (golden: triple) bonuses from Supports." Each Support applies to her once more (golden: twice
    more) than to her neighbours, and that adds to Evil Eye's extra application instead of multiplying it
    (`Support.applications`): regular Pea with Evil Eye gets 3 applications, golden 4. Confirmed by logs for stats,
    granted Slays and Baba Yaga's extra triggers (see `Support`).

    Unconditional, as the card text says. Hatball Fork's ruling "If you have Horn of Olympus, Empress Pea gets double
    bonuses from all of your Supports" is taken as a wording error (a decision, 2026-12-11), and the logs agree: Pea
    without Horn of Olympus got her extra application in Player.log 2026-12-11 fight 16 and 2026-12-08 fight 15.
    """
    display_name = 'Empress Pea'
    last_breath = True

    _attack = 5
    _health = 5
    _level = 6
    _tribes = {Tribe.GOOD, Tribe.ROYAL}

    @property
    def extra_support_applications(self):
        return 2 if self.golden else 1

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(PrincessPeaLastBreath)
