from sbbbattlesim.spells import registry as spell_registry
from sbbbattlesim.treasures import Treasure


class TreasureType(Treasure):
    display_name = 'Forking Rod'

    _level = 4

    def extra_casts(self, spell_id):
        """Forking Rod casts a spell that costs 2 or less twice. A discount can bring a dearer spell under that,
        which only the fight shows: the caller lists those in `Player.forked_spells`."""
        if spell_registry[spell_id].cost <= 2 or spell_id in self.player.forked_spells:
            return self.times()
        return 0
