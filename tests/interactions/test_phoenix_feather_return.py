import pytest

from sbbbattlesim import fight
from tests import make_character, make_player
from tests.interactions.test_last_breath_order import PreferRandom


@pytest.mark.parametrize('golden', (False, True))
def test_a_returned_character_keeps_its_stats_and_does_not_apply_its_summon_effect_again(golden):
    """
    Phoenix Feather brings the character back as it died, at full health; "when I'm summoned" effects (Shoulder
    Faeries' stats from the board) don't run again. Player.log 2026-12-09 fights 29 and 31: died 77/92, back 77/92.
    """
    player = make_player(
        raw=True,
        treasures=['SBB_TREASURE_PHOENIXFEATHER'],
        characters=[
            make_character(id='SBB_CHARACTER_GOODANDEVILSISTERS', position=1, attack=20, health=20, golden=golden),
            make_character(position=2, attack=3, health=3, tribes=['evil', 'good']),
        ],
    )
    enemy = make_player(raw=True, characters=[make_character(position=1, attack=25, health=1000)])
    fight(player, enemy, limit=1)

    faeries = player.characters[1]
    assert faeries is not None and faeries.id == 'SBB_CHARACTER_GOODANDEVILSISTERS'
    assert (faeries.attack, faeries.health) == (20, 20)


def _dies_and_comes_back(card, golden, others=()):
    """A 20/10 `card` in slot 1 dies attacking, and Phoenix Feather brings it back with Summoning Portal's +2/+2."""
    player = make_player(raw=True, level=6, treasures=['SBB_TREASURE_PHOENIXFEATHER', 'SBB_TREASURE_SUMMONINGCIRCLE',
                                                       "SBB_TREASURE_HERMES'BOOTS"],
                         characters=[make_character(id=card, position=1, attack=20, health=10, golden=golden), *others])
    enemy = make_player(raw=True, characters=[make_character(attack=25, health=1000)])
    fight(player, enemy, limit=1, rng=PreferRandom(lambda x: getattr(x, 'id', '') == 'SBB_CHARACTER_AIMY'))
    back = player.characters[1]
    assert (back.id, back.attack, back.health) == (card, 22, 12)
    return player, enemy


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('card, gives', (
    ('SBB_CHARACTER_GOODBOY', (20, 10)),
    ('SBB_CHARACTER_FRIENDLYGHOST', (20, 10)),
))
def test_a_returned_characters_last_breath_gives_the_stats_it_died_with(card, gives, golden):
    """
    The Feather's return arrives before the Last Breath of the same death, and gains on arriving (Summoning Portal). The
    Last Breath gives "my Attack and Health" as the character died: a golden Wombats in Disguise died 30/30, came back
    96/96 and gave 60/60 (Player.log 2026-12-23, round 17).
    """
    player, _ = _dies_and_comes_back(card, golden, [make_character(position=5, attack=1, health=1, tribes=['good'])])
    multiplier = 2 if golden else 1
    friend = player.characters[5]
    assert (friend.attack, friend.health) == (1 + gives[0] * multiplier, 1 + gives[1] * multiplier)


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('card, own, gives', (
    ('SBB_CHARACTER_WOMBATSINDISGUISE', (6, 6), (20, 10)),
    ('SBB_CHARACTER_TWEEDLEDEE', (0, 0), (10, 20)),
))
def test_a_returned_summoner_gives_its_summon_the_stats_it_died_with(card, own, gives, golden):
    player, _ = _dies_and_comes_back(card, golden)
    multiplier = 2 if golden else 1
    summoned = player.characters[2]
    portal = 4  # (the second summon of the brawl)
    assert (summoned.attack, summoned.health) == tuple(
        (stat + gift) * multiplier + portal for stat, gift in zip(own, gives))


@pytest.mark.parametrize('golden', (False, True))
def test_a_returned_wretched_mummy_deals_the_attack_it_died_with(golden):
    _, enemy = _dies_and_comes_back('SBB_CHARACTER_WRETCHEDMUMMY', golden)
    assert enemy.characters[1].health == 1000 - 20 - 20 * (2 if golden else 1)
