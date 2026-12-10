import logging

from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnBuff, OnDeath
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)

class PrincessPeaOnBuff(OnBuff):
    def handle(self, reason, stack, attack, health, takes_back=False, *args, **kwargs):
        if reason not in [ActionReason.SUPPORT_BUFF]:
            return
        # The support's own stats came once; she gets the rest of what her multiplier makes of them.
        extra = self.source.support_multiplier - 1
        Buff(reason=ActionReason.PRINCESS_PEA_SELFBUFF, source=self.source, targets=[self.source],
             attack=attack * extra, health=health * extra, takes_back=takes_back, stack=stack).resolve()

class PrincessPeaLastBreath(OnDeath):
    last_breath = True

    def handle(self, stack, reason, *args, **kwargs):
        chars = {action.source for action in self.manager._action_history if action.reason == ActionReason.SUPPORT_BUFF}
        if not chars:
            return

        golden_multiplier = 2 if self.manager.golden else 1
        Buff(reason=ActionReason.PRINCESS_PEA_BUFF, source=self.manager, targets=[*chars],
             attack=self.manager.attack * golden_multiplier, health=self.manager.max_health * golden_multiplier,
             stack=stack).execute()


class CharacterType(Character):
    display_name = 'Empress Pea'
    last_breath = True

    _attack = 5
    _health = 5
    _level = 6
    _tribes = {Tribe.GOOD, Tribe.ROYAL}

    @property
    def support_multiplier(self):
        # "I get double (golden: triple) bonuses from Supports": what a support makes of its stats here
        # (PrincessPeaOnBuff) and of the abilities it gives (Action._event_count) comes from this one number.
        return 3 if self.golden else 2

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(PrincessPeaOnBuff, priority=9999)
        self.register(PrincessPeaLastBreath)