"""
What a damaged character's current health does when its max health falls.

Rule (Player.log 2026-12-09 fight 23, and 37 rollbacks of damaged characters in the replay corpus): when a bonus ends
(a support's supporter leaves, an aura ends, a temporary buff runs out) the character keeps its current health unless
that is above the new max. A debuff is different: it takes current health away.
"""
import pytest

from sbbbattlesim.action import Buff, Support, Damage, ActionReason
from tests import make_player, make_character


def board(supported_id, golden=False, base_health=10, support_health=4):
    player = make_player(characters=[
        make_character(position=1, attack=1, health=1),
        make_character(id=supported_id, position=2, attack=2, health=base_health, golden=golden),
    ])
    supporter = player.characters[1]
    supported = player.characters[2]
    support = Support(source=supporter, health=support_health, targets=[supported])
    support.execute()
    return player, supported, support


def hurt(char, amount):
    Damage(reason=ActionReason.TEST, source=char, targets=[char], damage=amount).execute()


# (supported card, golden, max health a support of +4 adds in all, after the doubling the card does)
CARDS = [
    ('SBB_CHARACTER_BABYROOT', False, 4),
    ('SBB_CHARACTER_DUMBLEDWARF', False, 8),  # Double bonuses
    ('SBB_CHARACTER_DUMBLEDWARF', True, 12),  # golden: triple
    ('SPK_CHARACTER_PRINCESSPEA', False, 8),  # double bonuses from Supports
    ('SPK_CHARACTER_PRINCESSPEA', True, 12),
]


@pytest.mark.parametrize('card, golden, added', CARDS)
def test_a_damaged_character_keeps_its_current_health_when_a_support_ends(card, golden, added):
    player, char, support = board(card, golden)
    assert char.max_health == 10 + added
    hurt(char, char.max_health - 5)  # 5 health left, below the new max
    assert char.health == 5

    support.roll_back()

    assert (char.max_health, char.health) == (10, 5)


@pytest.mark.parametrize('card, golden, added', CARDS)
def test_a_lightly_damaged_character_drops_to_its_new_max_when_a_support_ends(card, golden, added):
    player, char, support = board(card, golden)
    hurt(char, 1)  # health is above the new max once the support is gone

    support.roll_back()

    assert (char.max_health, char.health) == (10, 10)


@pytest.mark.parametrize('card, golden, added', CARDS)
def test_a_debuff_takes_current_health_away(card, golden, added):
    player, char, support = board(card, golden, base_health=20)
    hurt(char, 3)
    before = char.health

    Buff(reason=ActionReason.TEST, source=player.characters[1], targets=[char], health=-4).execute()

    assert char.health < before
