"""Time Flies: summoned from the hand when one of your characters dies. (From the tracker's tests.)"""
import unittest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason
from tests import make_player

TIME_FLIES = 'SBB_CHARACTER_LEAPFROG'


def char(id='SBB_CHARACTER_CAT', position=1, attack=1, health=1, golden=False):
    return {'id': id, 'attack': attack, 'health': health, 'golden': golden, 'cost': 1, 'position': position,
            'keywords': [], 'tribes': ['animal'], 'quest_counter': 0}


def player(characters, hand=(), id='p'):
    return make_player(id=id, raw=True, hero='MISSING HERO', characters=characters, level=4, hand=list(hand))


def time_flies_summons(p):
    return [r for r in p.combat_records if r.reason == ActionReason.SUMMON and r.target.id == TIME_FLIES]


class TimeFliesTest(unittest.TestCase):
    def test_stats(self):
        from sbbbattlesim.characters import registry
        cls = registry[TIME_FLIES]
        self.assertEqual((cls._attack, cls._health, cls._level), (2, 2, 4))

    def test_on_a_full_board_each_death_makes_room_for_one_time_flies_at_the_dead_slot(self):
        # (With more free slots one death brings out more: TO-042, the simulator's tests/test_hand_summons.py.)
        p = player([char(position=slot) for slot in range(1, 8)],
                   hand=[char(TIME_FLIES, position=1, attack=2, health=2),
                         char(TIME_FLIES, position=2, attack=2, health=2)])
        p.despawn(p.characters[1], reason=ActionReason.DAMAGE_WHILE_DEFENDING)
        self.assertEqual(p.characters[1].id, TIME_FLIES)
        self.assertEqual(len(p.hand), 1)
        p.despawn(p.characters[2], reason=ActionReason.DAMAGE_WHILE_DEFENDING)
        self.assertEqual(p.characters[2].id, TIME_FLIES)
        self.assertEqual(p.hand, [])
        p.despawn(p.characters[1], reason=ActionReason.DAMAGE_WHILE_DEFENDING)  # nothing left in hand
        self.assertIsNone(p.characters[1])

    def test_after_the_dead_characters_last_breath(self):
        # Log: Black Cat dies, its Cat takes the slot, then Time Flies goes to the next free spawn slot
        p = player([char('SBB_CHARACTER_BLACKCAT', position=2), char(position=3), char(position=4)],
                   hand=[char(TIME_FLIES, attack=2, health=2)])
        p.despawn(p.characters[2], reason=ActionReason.DAMAGE_WHILE_DEFENDING)
        self.assertEqual(p.characters[2].id, 'SBB_CHARACTER_CAT')
        self.assertEqual(p.characters[1].id, TIME_FLIES)

    def test_fight_counts_the_summons(self):
        enemy = player([char(position=1, attack=50, health=50)], id='e')
        me = player([char(position=1)], hand=[char(TIME_FLIES, attack=2, health=2)] * 2)
        fight(me, enemy)
        self.assertEqual(len(time_flies_summons(me)), 2)

    def test_summons_stat_shows_for_time_flies_in_hand(self):
        # Issue #13: full board, two Black Cats and a Time Flies in hand showed "summons expected 2"
        from sbbbattlesim.stats import calculate_adv_stats
        enemy = player([char(position=1, attack=50, health=50)], id='e')
        me = player([char(position=1)], hand=[char(TIME_FLIES, attack=2, health=2)])
        fight(me, enemy)
        self.assertEqual(calculate_adv_stats(me).get('average_number_of_summons'), 1)

    def test_summons_average_is_not_floored(self):
        from sbbbattlesim.stats import registry
        self.assertEqual(registry.stats['average_number_of_summons'].merge([2, 3, 3]), 2.7)

    def test_transform_is_not_a_summon(self):
        from sbbbattlesim.characters import registry
        p = player([char(position=1)])
        p.transform(p.characters[1], registry['SBB_CHARACTER_CAT'].new(player=p, position=1, golden=False))
        self.assertEqual([r for r in p.combat_records if r.reason == ActionReason.SUMMON], [])

    def test_no_hand_no_summon(self):
        enemy = player([char(position=1, attack=50, health=50)], id='e')
        me = player([char(position=1)])
        fight(me, enemy)
        self.assertEqual(time_flies_summons(me), [])


if __name__ == '__main__':
    unittest.main()
