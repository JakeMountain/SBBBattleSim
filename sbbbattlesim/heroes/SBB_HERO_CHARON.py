from sbbbattlesim.action import Buff, Aura, ActionReason
from sbbbattlesim.events import OnDeath
from sbbbattlesim.heroes import Hero


class CharonOnDeath(OnDeath):
    last_breath = False

    def handle(self, stack, reason, *args, **kwargs):
        if self.manager._level < 2:
            return

        if not self.source.claim_once():
            return

        Buff(reason=ActionReason.CHARON_BUFF, source=self.source, targets=[self.manager],
             attack=2, health=1, permanent=True, stack=stack).execute()


class HeroType(Hero):
    display_name = 'Charon'
    aura = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(event=CharonOnDeath, priority=999, source=self)
