"""
"Reduce a stat to 1" (Poison Apple and Rotten Appletree for Health, Fog for Attack) sets the stat as it is *now* to 1:
damage already taken and buffs already given count. A hurt character is left alive at 1 Health, not killed.
Evidence: a golden Monster Book's Last Breath cast Poison Apple on a golden Scion of the Storm that had taken 10
damage; the game left it at 238/1.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason, Buff, Damage
from tests import make_character, make_player


def _facing(characters):
    caster = make_player(raw=True)
    victim = make_player(raw=True, characters=characters)
    caster.opponent, victim.opponent = victim, caster
    return caster, victim


@pytest.mark.parametrize('damage', (0, 1, 10, 28))
@pytest.mark.parametrize('buff', (0, 7))
def test_poison_apple_leaves_its_target_alive_at_1_health_however_hurt_or_buffed(damage, buff):
    caster, victim = _facing([make_character(position=1, attack=5, health=30)])
    target = victim.characters[1]
    if buff:
        Buff(reason=ActionReason.TEST, source=target, targets=[target], health=buff, temp=False).resolve()
    if damage:
        Damage(reason=ActionReason.TEST, source=target, targets=[target], damage=damage).resolve()

    caster.cast_spell('SBB_SPELL_POISONAPPLE')

    assert victim.characters[1] is target and not target.dead
    assert (target.attack, target.health) == (5, 1)


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('damage', (0, 10))
def test_rotten_appletree_leaves_its_attacker_alive_at_1_health_however_hurt(golden, damage):
    player = make_player(characters=[
        make_character(id='SBB_CHARACTER_ROTTENAPPLETREE', position=1, attack=0, health=50, golden=golden)])
    enemy = make_player(characters=[make_character(position=1, attack=1, health=30)])
    attacker = enemy.characters[1]
    if damage:
        Damage(reason=ActionReason.TEST, source=attacker, targets=[attacker], damage=damage).resolve()

    fight(player, enemy, limit=2)

    assert enemy.characters[1] is attacker and attacker.health == 1


@pytest.mark.parametrize('buff', (0, 7))
def test_fog_leaves_its_target_at_1_attack_however_buffed(buff):
    caster, victim = _facing([make_character(id='SBB_CHARACTER_FOXTAILARCHER', position=5, attack=10, health=10)])
    target = victim.characters[5]
    if buff:
        Buff(reason=ActionReason.TEST, source=target, targets=[target], attack=buff, temp=False).resolve()

    caster.cast_spell('SBB_SPELL_FOG')

    assert (target.attack, target.health) == (1, 10)
