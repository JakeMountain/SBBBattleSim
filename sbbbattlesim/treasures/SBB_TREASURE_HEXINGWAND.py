from sbbbattlesim.action import Aura, ActionReason
from sbbbattlesim.treasures import Treasure


class TreasureType(Treasure):
    """
    "Your characters have +5/+5 if you started with fewer than 7." An aura like any other once it is known to be on:
    lent to the starting characters, whose stats already have it, and to those that arrive later. A card in the hand
    is shown with it when there would be fewer than 7 with that card among them (TO-043).
    """
    display_name = 'Monkey\'s Paw'
    aura = True

    _level = 5
    _fewer_than = 7

    def count_starting_board(self):
        count = len(self.player.valid_characters())
        if count >= self._fewer_than:
            return
        stats = self.times(5)
        in_hand = (stats, stats) if count + 1 < self._fewer_than else (0, 0)
        self.aura = Aura(reason=ActionReason.MONKEYS_PAW, source=self, health=stats, attack=stats,
                         in_hand=lambda _: in_hand)
        self.player.add_aura(self.aura, setup=True)
