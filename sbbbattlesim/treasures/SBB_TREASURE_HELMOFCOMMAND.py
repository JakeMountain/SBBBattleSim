from sbbbattlesim.treasures import Treasure


class TreasureType(Treasure):
    """
    "Double your Support bonuses": each of your Supports applies once more (`Support.applications`). With a Mimic,
    twice more (`times()`: "a treasure that doubles something triples it", Hatball Fork; hypothesis, no log has had
    Evil Eye with a Mimic). With Empress Pea her extra applications add to these (confirmed by logs, see `Support`).
    """
    display_name = 'Evil Eye'

    _level = 5

    def extra_support_applications(self) -> int:
        return self.times(1)
