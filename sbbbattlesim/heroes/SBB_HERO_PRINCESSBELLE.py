from sbbbattlesim.action import Aura, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.heroes import Hero
from sbbbattlesim.utils import Tribe


def beauty_tribe_shift(tribes: set):
    """
    "All your characters are Good. Your abilities that affect Evil characters affect Good characters": every character
    of Beauty's side is Good and Evil, whatever it is by itself. The game shows exactly that: in the logs every
    character of a Beauty board carries both, the Neutral ones (Dwarves, Wizard's Familiar, Big Pigs, Sporko) and the
    tribeless Statue ("Subtypes:Good,Evil") included, and so do characters summoned mid-fight. Abilities read it too:
    a Great Pumpkin under Beauty summoned for a dead Wizard's Familiar (a Neutral Animal Mage) as for its dead Evil
    characters (shared log 0e4ee183, fight 13).

    It is the last word on Good and Evil: with Corrupted Heartwood ("are Evil") a Beauty board's Treants are still
    shown Good and Evil. So the aura runs after every other aura that changes tribes (its priority is below theirs).
    """
    tribes.update((Tribe.GOOD, Tribe.EVIL))


class HeroType(Hero):
    display_name = 'Beauty'
    aura = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(reason=ActionReason.BEAUTY_TRIBE_SHIFT, tribe_shift=beauty_tribe_shift, source=self, priority=-100)
