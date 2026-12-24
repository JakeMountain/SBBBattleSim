"""
"Summon a character and give it my Attack and Health" (Wombats in Disguise, Tweedle Dee): what the summoner gives is a
bonus the new character gains, not its own stats (TO-046 in the tracker's docs/combat-trigger-order.md).
"""
import pytest

from sbbbattlesim import fight
from tests import make_character, make_player
from tests.interactions.test_last_breath_order import PreferRandom

AMY = 'SBB_CHARACTER_AIMY'  # (6/6, no ability but Ranged)
BURN_BEARD = 'SBB_CHARACTER_BURNINGTREE'
ECHOWOOD = 'SBB_CHARACTER_ECHOWOODSHAMBLER'
WOMBATS = 'SBB_CHARACTER_WOMBATSINDISGUISE'
TWEEDLE_DEE = 'SBB_CHARACTER_TWEEDLEDEE'


def _dies_summoning(summoner, golden=False, summoned=AMY, others=(), treasures=()):
    """A 16/9 `summoner` in slot 1 dies; a random summon picks `summoned`."""
    player = make_player(raw=True, level=6, treasures=list(treasures), characters=[
        make_character(id=summoner, position=1, attack=16, health=9, golden=golden), *others])
    enemy = make_player(raw=True, treasures=["SBB_TREASURE_HERMES'BOOTS"],
                        characters=[make_character(attack=500, health=5000)])
    fight(player, enemy, limit=1, rng=PreferRandom(
        lambda x: getattr(x, 'position', 0) == 1 or getattr(x, 'id', '') == summoned))
    return player


@pytest.mark.parametrize('echowood_golden', (False, True))
@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('summoner, gift', ((WOMBATS, (16, 9)), (TWEEDLE_DEE, (9, 16))))
def test_echowood_gains_what_a_summoner_gives_its_summon_and_not_the_summons_own_stats(
        summoner, gift, golden, echowood_golden):
    player = _dies_summoning(summoner, golden, others=[
        make_character(id=ECHOWOOD, position=7, attack=1, health=1, golden=echowood_golden)])
    multiplier = (2 if golden else 1) * (2 if echowood_golden else 1)
    echowood = player.characters[7]
    assert (echowood.attack, echowood.health) == (1 + gift[0] * multiplier, 1 + gift[1] * multiplier)


def test_the_summon_reacts_to_what_it_is_given_as_to_any_bonus():
    """Burn Beard (4/20): "Bonuses to my Attack also add to my Health". Seen: 4/20 came out 14/46 from a 10/16 gift."""
    burn_beard = _dies_summoning(WOMBATS, summoned=BURN_BEARD).characters[1]
    assert (burn_beard.attack, burn_beard.health) == (4 + 16, 20 + 9 + 16)


@pytest.mark.parametrize('summoner, stats', ((WOMBATS, (6 + 16, 6 + 9)), (TWEEDLE_DEE, (9, 16))))
def test_a_copy_of_the_summon_has_what_it_was_given(summoner, stats):
    player = _dies_summoning(summoner, treasures=['SBB_TREASURE_REDUPLICATOR'])
    assert [(player.characters[slot].attack, player.characters[slot].health) for slot in (1, 2)] == [stats, stats]
