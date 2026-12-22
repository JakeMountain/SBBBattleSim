"""
What a golden character summons. A golden summoner's token is not golden unless its text says "Upgraded": the game
makes the card data's Regular card with golden stats (the `SBB_CHARACTER_<X>_GOLDEN` rows: Sheep, Cat, Evil Sheep,
Big Pig, Papa Bear, Mama Bear). It has the golden numbers, but things that look at golden characters (The Fates'
"Your Upgraded characters have +3/+3") don't count it. The Great Pumpkin and Wombats in Disguise say "Upgraded",
and theirs are golden.

The real fight: 2026-12-14 fight 10, where a golden Baby Bear's 8/8 Papa Bear had no Flags:+G and our Southern
Siren's copy of it arrived 14/16, without The Fates' +3/+3; that copy's Last Breath summoned a 12/12 Mama.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import die_together
from sbbbattlesim.characters import registry as character_registry
from tests import make_character, make_player

FATES = 'SBB_HERO_FATE'

TOKEN_SUMMONERS = (  # (golden summoner, what it summons, the golden stats the text gives)
    ('SBB_CHARACTER_BABYBEAR', 'Papa Bear', (8, 8)),
    ('SBB_CHARACTER_PAPABEAR', 'Mama Bear', (12, 12)),
    ('SBB_CHARACTER_BLACKCAT', 'Cat', (2, 2)),
)
UPGRADED_SUMMONERS = ('SBB_CHARACTER_PUMPKINKING', 'SBB_CHARACTER_WOMBATSINDISGUISE')


def _summon_after_death(summoner, hero=''):
    player = make_player(raw=True, hero=hero, level=6, characters=[
        make_character(id=summoner, position=1, attack=1, health=1, golden=True,
                       tribes=character_registry[summoner]._tribes)])
    enemy = make_player(raw=True, characters=[make_character(attack=500, health=500)])
    fight(player, enemy, limit=1)
    return player.characters[1]


@pytest.mark.parametrize('summoner,name,stats', TOKEN_SUMMONERS)
def test_a_golden_summoners_token_has_golden_stats_but_is_not_upgraded(summoner, name, stats):
    token = _summon_after_death(summoner)
    assert token.display_name == name
    assert (token.attack, token.health) == stats
    assert not token.golden


@pytest.mark.parametrize('summoner,name,stats', TOKEN_SUMMONERS)
def test_the_fates_does_not_reach_a_golden_summoners_token(summoner, name, stats):
    token = _summon_after_death(summoner, hero=FATES)
    assert (token.attack, token.health) == stats


@pytest.mark.parametrize('summoner', UPGRADED_SUMMONERS)
def test_a_summoner_whose_text_says_upgraded_summons_a_golden_character(summoner):
    token = _summon_after_death(summoner)
    assert token is not None and token.golden


def test_the_papa_bear_a_golden_baby_bear_summons_summons_a_12_12_mama_bear():
    player = make_player(raw=True, hero=FATES, characters=[
        make_character(id='SBB_CHARACTER_BABYBEAR', position=6, attack=1, health=1, golden=True)])
    enemy = make_player(raw=True, characters=[make_character(attack=500, health=500)])
    fight(player, enemy, limit=2)
    mama = player.characters[6]
    assert mama.display_name == 'Mama Bear'
    assert (mama.attack, mama.health, mama.golden) == (12, 12, False)


@pytest.mark.parametrize('golden_baby_bear,mama_stats', ((False, 6), (True, 12)))
def test_a_southern_siren_copy_of_a_papa_bear_summons_the_same_mama_bear(golden_baby_bear, mama_stats):
    """The copy is of the same card: the 8/8 Papa from a golden Baby Bear still summons the 12/12 Mama."""
    enemy = make_player(raw=True, characters=[
        make_character(id='SBB_CHARACTER_BABYBEAR', position=1, attack=1, health=1, golden=golden_baby_bear)],
        treasures=["SBB_TREASURE_HERMES'BOOTS"])  # (the Baby Bear attacks first; who did was left to chance: flaky)
    player = make_player(raw=True, characters=[
        make_character(id='SBB_CHARACTER_LOBO', position=1, attack=100, health=100)])
    fight(player, enemy, limit=2)  # the Baby Bear dies attacking the Siren, she slays its Papa: one copy of the Papa
    copy = player.characters[2]
    assert copy is not None and copy.display_name == 'Papa Bear'
    assert not copy.golden
    die_together([copy])
    mama = player.characters[2]
    assert mama.display_name == 'Mama Bear' and (mama.attack, mama.health) == (mama_stats, mama_stats)
