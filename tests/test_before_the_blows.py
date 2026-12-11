"""
What plays once an attack's target is chosen and before the blows (combat-trigger-order.md TO-039), in this order:
the attacker's side's "when it attacks" triggers (Oni Tyrant, Spear of Achilles), the defender's "when I'm attacked"
(Rotten Appletree: the attacker's Health becomes 1), then Medusa's transform of her target. Every order here is the
game's, from the logs: Oni Tyrant before the Appletree 5 of 5, the Appletree before Medusa 5 of 5, Oni Tyrant before
Medusa 42 of 42.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

BOOTS = "SBB_TREASURE_HERMES'BOOTS"  # the attacker's side attacks first
APPLETREE = 'SBB_CHARACTER_ROTTENAPPLETREE'
MEDUSA = 'SBB_CHARACTER_MEDUSA'
ONI = 'SBB_CHARACTER_MONSTERLORD'
SPEAR = 'SBB_TREASURE_SPEAROFACHILLES'
STATUES = ('SBB_CHARACTER_STATUE', 'SBB_CHARACTER_GOLDENSTATUE')


def _attack_an_appletree(attacker, golden_tree=False, on_side=(), treasures=()):
    """One attack: `attacker` (slot 1) hits a lone Rotten Appletree. Returns (attacking player, defending player)."""
    player = make_player(characters=[attacker, *on_side], treasures=[BOOTS, *treasures])
    enemy = make_player(characters=[make_character(id=APPLETREE, position=1, attack=0, health=200,
                                                   golden=golden_tree)])
    fight(player, enemy, limit=1)
    return player, enemy


# (what the attacker's side has, the attacker, the bonus it gets when it attacks)
_ATTACKERS_SIDE_BONUSES = {
    'nothing, melee': ((), (), make_character(position=1, attack=5, health=30), 0),
    'nothing, ranged': ((), (), make_character(id='SBB_CHARACTER_COURTWIZARD', position=1, attack=5, health=30), 0),
    'Oni Tyrant': ([make_character(id=ONI, position=5, attack=13, health=13)], (),
                   make_character(position=1, attack=5, health=30, tribes=[Tribe.MONSTER]), 13),
    'golden Oni Tyrant': ([make_character(id=ONI, position=5, attack=26, health=26, golden=True)], (),
                          make_character(position=1, attack=5, health=30, tribes=[Tribe.MONSTER]), 26),
    'Spear of Achilles, melee': ((), [SPEAR], make_character(position=1, attack=5, health=30), 7),
    'Spear of Achilles, ranged': ((), [SPEAR], make_character(id='SBB_CHARACTER_COURTWIZARD', position=1, attack=5,
                                                              health=30), 7),
}


@pytest.mark.parametrize('golden_tree', (False, True))
@pytest.mark.parametrize('case', _ATTACKERS_SIDE_BONUSES)
def test_an_appletree_leaves_its_attacker_at_1_health_after_the_attackers_own_bonus(case, golden_tree):
    on_side, treasures, attacker, bonus = _ATTACKERS_SIDE_BONUSES[case]
    player, _ = _attack_an_appletree(attacker, golden_tree, on_side, treasures)

    hit = player.characters[1]
    assert hit.attack == 5 + bonus  # the bonus came first and its Attack stays
    assert hit.health == 1  # ...and the Appletree took the Health down to 1 after it, ranged attacker or not


@pytest.mark.parametrize('golden_tree', (False, True))
@pytest.mark.parametrize('golden_medusa', (False, True))
def test_an_appletree_medusa_attacks_lowers_her_to_1_health_before_she_turns_it_to_stone(golden_medusa, golden_tree):
    medusa = make_character(id=MEDUSA, position=1, attack=10, health=10, golden=golden_medusa)
    player, enemy = _attack_an_appletree(medusa, golden_tree)

    assert player.characters[1].health == 1
    assert not any(char.id == APPLETREE for char in enemy.valid_characters())
    assert enemy.characters[1] is None or enemy.characters[1].id in STATUES  # (the Statue she hit may have died)


def test_medusa_takes_oni_tyrants_bonus_then_the_appletrees_cut_then_turns_it_to_stone():
    medusa = make_character(id=MEDUSA, position=1, attack=3, health=3, tribes=[Tribe.MONSTER])
    oni = make_character(id=ONI, position=5, attack=13, health=13)
    player, enemy = _attack_an_appletree(medusa, on_side=[oni])

    assert (player.characters[1].attack, player.characters[1].health) == (16, 1)
    assert not any(char.id == APPLETREE for char in enemy.valid_characters())


def test_medusa_still_turns_an_ordinary_defender_to_stone_and_keeps_her_health():
    player = make_player(characters=[make_character(id=MEDUSA, position=1, attack=3, health=10)], treasures=[BOOTS])
    enemy = make_player(characters=[make_character(position=1, attack=50, health=50)])
    fight(player, enemy, limit=1)

    assert player.characters[1].health == 10  # the Statue hit back for 0
    assert enemy.characters[1].id == 'SBB_CHARACTER_STATUE'
    assert (enemy.characters[1].attack, enemy.characters[1].health) == (0, 3)
