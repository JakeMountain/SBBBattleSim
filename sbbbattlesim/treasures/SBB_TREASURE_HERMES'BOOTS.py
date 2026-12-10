from sbbbattlesim.treasures import Treasure


class TreasureType(Treasure):
    display_name = 'Hermes Boots'
    attacks_first = True  # "You attack first" (doubled by Mimic/Collector: see combat.who_goes_first)

    _level = 2
