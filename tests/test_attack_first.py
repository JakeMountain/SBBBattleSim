import pytest

from sbbbattlesim import fight
from tests import make_character, make_player

# Each way to "attack first" and how many such effects it is worth (the player with more goes first).
BEANS = dict(spells=['SBB_SPELL_HERMESMAGICBEANS'])
SANDALS = dict(treasures=["SBB_TREASURE_HERMES'BOOTS"])
DRACULA = dict(hero='SBB_HERO_DRACULA')
MIMIC_SANDALS = dict(treasures=["SBB_TREASURE_HERMES'BOOTS", 'SBB_TREASURE_TREASURECHEST'])  # Mimic doubles them
COLLECTOR_SANDALS = dict(hero='SBB_HERO_THECOLLECTOR', treasures=["SBB_TREASURE_HERMES'BOOTS"])  # level 2: doubled
BOTH_SANDALS = dict(hero='SBB_HERO_THECOLLECTOR',
                    treasures=["SBB_TREASURE_HERMES'BOOTS", 'SBB_TREASURE_TREASURECHEST'])  # tripled
NOTHING = {}
# A knocked-out player's ghost has no hero ability (TO-037): no Dracula, no Celestial Tiger doubling.
GHOST_DRACULA = dict(DRACULA, knocked_out=True)
GHOST_COLLECTOR_SANDALS = dict(COLLECTOR_SANDALS, knocked_out=True)  # 1, like plain Sandals


def first_attacker(player_kwargs, enemy_kwargs):
    player = make_player(id='player', characters=[make_character()], **player_kwargs)
    enemy = make_player(id='enemy', characters=[make_character()], **enemy_kwargs)
    return fight(player, enemy).first_attacker


@pytest.mark.parametrize('stronger, weaker', (
    (BEANS, NOTHING),
    (SANDALS, NOTHING),
    (DRACULA, NOTHING),
    (MIMIC_SANDALS, BEANS),  # 2 against 1
    (COLLECTOR_SANDALS, DRACULA),
    (BOTH_SANDALS, MIMIC_SANDALS),  # 3 against 2
    (BOTH_SANDALS, dict(BEANS, **DRACULA)),  # 3 against 2
    (BEANS, GHOST_DRACULA),
    (MIMIC_SANDALS, GHOST_COLLECTOR_SANDALS),  # 2 against 1
))
@pytest.mark.parametrize('seat', ('player', 'enemy'))
def test_the_player_with_more_attack_first_effects_attacks_first(stronger, weaker, seat):
    for _ in range(5):  # a tie would be a coin flip: several fights make a wrong answer likely to show
        if seat == 'player':
            assert first_attacker(stronger, weaker) == 'player'
        else:
            assert first_attacker(weaker, stronger) == 'enemy'


@pytest.mark.parametrize('one, other', (
    (BEANS, SANDALS),
    (SANDALS, DRACULA),
    (DRACULA, BEANS),
    (MIMIC_SANDALS, dict(BEANS, **DRACULA)),
    (NOTHING, NOTHING),
    (SANDALS, GHOST_COLLECTOR_SANDALS),
    (NOTHING, GHOST_DRACULA),
))
def test_equal_attack_first_effects_are_decided_randomly(one, other):
    assert {first_attacker(one, other) for _ in range(40)} == {'player', 'enemy'}
