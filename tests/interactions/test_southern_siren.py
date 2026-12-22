import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player


@pytest.mark.parametrize('attacker_golden', (True, False))
@pytest.mark.parametrize('defender_golden', (True, False))
def test_southern_siren(attacker_golden, defender_golden):
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_LOBO', position=1, attack=1, health=1, golden=attacker_golden),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(attack=0, health=1, golden=defender_golden, tribes=[Tribe.DWARF])],
    )
    fight(player, enemy, limit=1)


    units_to_check = []
    units_to_check.append(player.characters[2])
    if attacker_golden:
        units_to_check.append(player.characters[3])

    for utc in units_to_check:
        assert utc is not None
        assert utc.golden is defender_golden
        assert utc.tribes == type(utc.tribes)([Tribe.DWARF])


def test_southern_siren_positioncheck():
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_LOBO', position=1, attack=1, health=1, golden=True),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(attack=0, health=1)],
    )
    fight(player, enemy, limit=1)

    assert player.characters[2].position == 2
    assert player.characters[3].position == 3



def test_southern_siren_steal_shadowassassin_buff():
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_LOBO', position=1, attack=1, health=1),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(id="SBB_CHARACTER_SHADOWASSASSIN", attack=0, health=1)],
    )
    fight(player, enemy, limit=1)

    assert player.characters[2].position == 2

    assert player.characters[2].attack == 1
    buffs = [r for r in player.characters[2]._action_history if r.reason == ActionReason.SHADOW_ASSASSIN_ON_SLAY_BUFF]

    assert len(buffs) == 1
    assert sum([b.attack for b in buffs]) == 1
    assert sum([b.health for b in buffs]) == 0
    

# A side's slay watchers see a slay as it plays, the ones its own ability brought in included, though the slayer died
# and left the board (TO-041). A golden Siren died slaying a golden Jormungand: both copies got +40/+40 for her slay
# (Player.log 2026-12-11 fight 17).
SLAY_WATCHERS = (
    # (watcher, golden, what one slay gives it: attack, health)
    ('SBB_CHARACTER_WORLDSERPENT', False, (20, 20)),
    ('SBB_CHARACTER_WORLDSERPENT', True, (40, 40)),
    ('SBB_CHARACTER_SHADOWASSASSIN', False, (1, 0)),
    ('SBB_CHARACTER_SHADOWASSASSIN', True, (2, 0)),
)


@pytest.mark.parametrize('siren_golden', (False, True))
@pytest.mark.parametrize('watcher, golden, gain', SLAY_WATCHERS)
def test_a_slay_watcher_the_dead_sirens_slay_copies_sees_her_slay(watcher, golden, gain, siren_golden):
    player = make_player(raw=True, characters=[
        make_character(id='SBB_CHARACTER_LOBO', position=1, attack=100, health=1, golden=siren_golden)],
        treasures=["SBB_TREASURE_HERMES'BOOTS"])  # (attacks first)
    enemy = make_player(raw=True, characters=[
        make_character(id=watcher, position=1, attack=10, health=30, golden=golden)])
    fight(player, enemy, limit=1)

    copies = [char for char in player.valid_characters() if char.id == watcher]
    assert len(copies) == (2 if siren_golden else 1)
    for copy in copies:
        assert (copy.attack, copy.health) == (10 + gain[0], 30 + gain[1])


def test_a_slay_watcher_on_the_board_sees_a_dead_slayers_slay_once():
    player = make_player(raw=True, characters=[
        make_character(id='SBB_CHARACTER_LOBO', position=1, attack=100, health=1),
        make_character(id='SBB_CHARACTER_SHADOWASSASSIN', position=5, attack=2, health=4)],
        treasures=["SBB_TREASURE_HERMES'BOOTS"])
    enemy = make_player(raw=True, characters=[make_character(position=1, attack=10, health=30)])
    fight(player, enemy, limit=1)

    assert player.characters[5].attack == 3
