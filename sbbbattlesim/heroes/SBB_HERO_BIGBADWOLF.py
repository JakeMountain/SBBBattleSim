from sbbbattlesim.action import Aura, ActionReason
from sbbbattlesim.heroes import Hero


class HeroType(Hero):
    """
    "Your characters have +5/+5." Also what Grandmother becomes at level 6: the log then names the hero BigBadWolf.

    An aura like any other: lent by the board, so a copy that leaves it (Southern Siren's copy of a slain character)
    leaves the +5/+5 behind (a golden Cupid logged 7/31 under it and its side's Sword of Fire and Ice was copied
    with 20 Health: game.log 2026-12-14 fight 11), and a character summoned on its side mid-fight gets it.
    """
    display_name = 'Big Bad Wolf'
    aura = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aura = Aura(reason=ActionReason.BIG_BAD_WOLF_BUFF, source=self, attack=5, health=5)
