"""Muerte ("Double your first Last Breath ability each brawl"): the double plays straight after the Last Breath it
doubles, before what the death sets off next; of Last Breaths that trigger together, the last to play is doubled
(TO-048 in the tracker's docs/combat-trigger-order.md)."""
import pytest

from sbbbattlesim import fight
from tests import make_character, make_player

BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''
TIME_FLIES = 'SBB_CHARACTER_LEAPFROG'


@pytest.mark.parametrize('summoner, summoned', (
    ('SBB_CHARACTER_BLACKCAT', 'SBB_CHARACTER_CAT'),
    ('SBB_CHARACTER_PAPABEAR', 'SBB_CHARACTER_MAMABEAR'),
    ('SBB_CHARACTER_BABYBEAR', 'SBB_CHARACTER_PAPABEAR'),
    ('SBB_CHARACTER_TWEEDLEDEE', 'SBB_CHARACTER_TWEEDLEDUM'),
))
@pytest.mark.parametrize('free_slots', (0, 1))
def test_a_doubled_last_breath_summons_twice_before_a_time_flies_comes_out(summoner, summoned, free_slots):
    """With one more slot free than the dead character's, both summons take the room and Time Flies waits in the hand."""
    others = [make_character(position=slot, attack=0, health=100) for slot in (2, 5, 6, 7, 4)[:5 - free_slots]]
    player = make_player(raw=True, hero='SBB_HERO_MUERTE', characters=[
        make_character(id=summoner, position=3, attack=1, health=1),
        make_character(position=1, attack=0, health=100), *others],
        hand=[make_character(id=TIME_FLIES, attack=2, health=2)])
    enemy = make_player(raw=True, treasures=[BOOTS], characters=[make_character(attack=100, health=1000)])

    class HitsSlot3:
        def choice(self, seq):
            return next((x for x in seq if getattr(x, 'position', 0) == 3), seq[0])

        def sample(self, seq, k):
            return list(seq)[:k]

    fight(player, enemy, limit=1, rng=HitsSlot3())
    ids = [char.id for char in player.characters.values() if char is not None]
    assert ids.count(summoned) == 1 + free_slots
    assert TIME_FLIES not in ids


def test_of_last_breaths_that_trigger_together_the_last_to_play_is_doubled():
    """Seen: two Friendly Spirits in slots 5 and 6 died together. Slot 6's played once, then slot 5's twice."""
    player = make_player(raw=True, hero='SBB_HERO_MUERTE', characters=[
        make_character(position=1, attack=0, health=100),
        make_character(id='SBB_CHARACTER_FRIENDLYGHOST', position=5, attack=1, health=1),
        make_character(id='SBB_CHARACTER_FRIENDLYGHOST', position=6, attack=10, health=1)])
    enemy = make_player(raw=True, characters=[make_character(attack=0, health=1000)],
                        spells=['SBB_SPELL_FALLINGSTARS'])
    fight(player, enemy, limit=0)
    assert player.characters[1].attack == 10 + 1 + 1


def test_only_one_last_breath_is_doubled():
    player = make_player(raw=True, hero='SBB_HERO_MUERTE', characters=[
        make_character(id='SBB_CHARACTER_BLACKCAT', position=1, attack=1, health=1),
        make_character(id='SBB_CHARACTER_BLACKCAT', position=2, attack=1, health=1)])
    enemy = make_player(raw=True, characters=[make_character(attack=0, health=1000)],
                        spells=['SBB_SPELL_EARTHQUAKE'])
    fight(player, enemy, limit=0)
    assert [char.id for char in player.characters.values() if char is not None] == ['SBB_CHARACTER_CAT'] * 3
