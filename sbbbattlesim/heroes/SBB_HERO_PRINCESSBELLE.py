from sbbbattlesim.action import Aura, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.heroes import Hero
from sbbbattlesim.utils import Tribe


def beauty_tribe_shift(tribes: set):
    if Tribe.GOOD in tribes:
        tribes.add(Tribe.EVIL)
    elif Tribe.EVIL in tribes:
        tribes.add(Tribe.GOOD)


class HeroType(Hero):
    display_name = 'Beauty'
    aura = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(reason=ActionReason.BEAUTY_TRIBE_SHIFT, tribe_shift=beauty_tribe_shift, source=self, priority=-100)
