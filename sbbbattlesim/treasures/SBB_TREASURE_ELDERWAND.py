from sbbbattlesim.treasures import Treasure


class TreasureType(Treasure):
    """Wand of Weirding: "When you buy a spell, cast it twice". The spells the player starts the fight with are the
    ones bought, so each is cast once more (the opponent's Lightning Bolt hit two characters in a real fight). The
    Mimic doubles that, as played: 3 casts."""
    display_name = '''Wand of Weirding'''

    _level = 6

    def extra_casts(self, spell_id):
        return self.times()
