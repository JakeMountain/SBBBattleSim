import pytest

from sbbbattlesim import fight
from tests import make_character, make_player

WAND = 'SBB_TREASURE_ELDERWAND'
ROD = 'SBB_TREASURE_COMPACTMIRROR'
MIMIC = 'SBB_TREASURE_TREASURECHEST'


def _fight_with_spell(*spells, treasures, **given):
    player = make_player(raw=True, characters=[make_character(id='', attack=0, health=1, position=5)],
                         spells=list(spells), treasures=treasures, **given)
    enemy = make_player(raw=True, characters=[make_character(id='', attack=0, health=1000, position=5)])
    fight(player, enemy, limit=0)
    return player, enemy


@pytest.mark.parametrize('treasures, casts', (
    ([], 1),
    ([WAND], 2),  # "When you buy a spell, cast it twice": the opponent's Bolt hit two characters in a real fight
    ([ROD], 2),  # "Cast spells that cost 2 or less twice"
    ([WAND, MIMIC], 3),  # the Mimic doubles the extra cast (as played)
    ([ROD, MIMIC], 3),
    ([WAND, ROD], 3),  # each adds a cast
))
def test_extra_spell_casts_for_a_spell_costing_2_or_less(treasures, casts):
    _, enemy = _fight_with_spell('SBB_SPELL_LIGHTNINGBOLT', treasures=treasures)  # costs 2: 10 damage per cast
    assert enemy.characters[5].health == 1000 - 10 * casts


@pytest.mark.parametrize('treasures, forked, casts', (
    ([WAND], (), 2),  # the Wand doubles any spell
    ([ROD], (), 1),  # Smite costs 3
    ([ROD], ('SBB_SPELL_DISINTEGRATE',), 2),  # ... unless a discount brought it under (seen with Blessing of Athena)
    ([ROD, MIMIC], ('SBB_SPELL_DISINTEGRATE',), 3),
    ([ROD, MIMIC], (), 1),
))
def test_extra_spell_casts_for_a_dearer_spell(treasures, forked, casts):
    _, enemy = _fight_with_spell('SBB_SPELL_DISINTEGRATE', treasures=treasures, forked_spells=forked)  # costs 3: 30 damage per cast
    assert enemy.characters[5].health == 1000 - 30 * casts


REPEATING = ([WAND], [ROD], [WAND, ROD], [WAND, MIMIC], [ROD, MIMIC])


@pytest.mark.parametrize('treasures', REPEATING)
def test_a_spell_you_did_not_buy_is_cast_once(treasures):
    # "When you buy a spell": a spell that Genie's Wish cast wasn't bought (2026-12-23, a Poison Apple with a Wand of
    # Weirding; 2027-01-01, a Toil and Trouble with a Forking Rod: each acted once).
    bolt = 'SBB_SPELL_LIGHTNINGBOLT'
    _, enemy = _fight_with_spell(bolt, treasures=treasures, unbought_spells=[bolt])
    assert enemy.characters[5].health == 1000 - 10


@pytest.mark.parametrize('treasures', REPEATING)
def test_loki_buys_no_spells_so_his_are_cast_once(treasures):
    _, enemy = _fight_with_spell('SBB_SPELL_LIGHTNINGBOLT', treasures=treasures, hero='SBB_HERO_LOKI')
    assert enemy.characters[5].health == 1000 - 10


def test_every_spell_cast_in_a_round_acts_and_only_the_bought_ones_twice():
    # Two Lightning Bolts (10 each), one of them bought, and a Smite (30) that wasn't.
    bolt, smite = 'SBB_SPELL_LIGHTNINGBOLT', 'SBB_SPELL_DISINTEGRATE'
    _, enemy = _fight_with_spell(bolt, smite, bolt, treasures=[WAND], unbought_spells=[smite, bolt])
    assert enemy.characters[5].health == 1000 - 3 * 10 - 30
