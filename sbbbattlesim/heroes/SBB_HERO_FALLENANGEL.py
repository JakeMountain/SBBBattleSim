from sbbbattlesim.action import Aura, ActionReason
from sbbbattlesim.heroes import Hero
from sbbbattlesim.utils import Tribe


class HeroType(Hero):
    """
    "Your characters have +2 Attack if you start with three Evil characters, and +2 Health if you start with three
    Good characters." The aura is recorded as lent to the starting characters like any other; what it lends is known
    once they are counted, by the tribes their side's auras give them.
    Hypothesis: a card in the hand counts itself, as under Monkey's Paw (TO-043); no log has shown this hero's hand.
    """
    display_name = 'Fallen Angel'
    aura = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(reason=ActionReason.FALLEN_ANGEL_BUFF, source=self, priority=1e99, in_hand=self._stats)

    def _stats(self, *joining) -> tuple:
        """(attack, health) lent when these characters join those on the board."""
        characters = [*self.player.valid_characters(), *joining]
        evil, good = (sum(tribe in char.tribes for char in characters) for tribe in (Tribe.EVIL, Tribe.GOOD))
        return 2 if evil >= 3 else 0, 2 if good >= 3 else 0

    def count_starting_board(self):
        self.aura.attack, self.aura.health = self._stats()
