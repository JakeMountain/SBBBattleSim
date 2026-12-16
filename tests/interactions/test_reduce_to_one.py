"""
"Reduce a stat to 1" (Poison Apple and Rotten Appletree for Health, Fog for Attack) sets the stat as it is *now* to 1:
damage already taken and buffs already given count. A hurt character is left alive at 1 Health, not killed.
Evidence: a golden Monster Book's Last Breath cast Poison Apple on a golden Scion of the Storm that had taken 10
damage; the game left it at 238/1.

For Health, the damage goes too: the character is now a 1-Health character, not a hurt one. Every hit on a hurt
character in the logs drops the damage bracket (Tweedle Dee 55/14(-27) -> 55/1; 7 of 7), and a golden Tweedle Dee
left 55/1 that way made a 2/110 Dum, so what reads max Health reads 1 (2026-12-11-b fight 14).
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason, Aura, Buff, Damage, Support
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



REDUCERS = ('SBB_SPELL_POISONAPPLE', 'SBB_CHARACTER_ROTTENAPPLETREE')


def _hurt_then_reduced(reducer, character, damage, reducer_attack):
    """`character`, hurt by `damage` before the fight, in slot 1 of a side that attacks first (Hermes' Boots),
    against a side that reduces its Health to 1: by Poison Apple at the start, or by a Rotten Appletree
    it attacks. The reducing side's character in slot 1 has `reducer_attack`. Returns (side, character)."""
    victim = make_player(raw=True, characters=[character], treasures=["SBB_TREASURE_HERMES'BOOTS"])
    target = victim.characters[1]
    Damage(reason=ActionReason.TEST, source=target, targets=[target], damage=damage).resolve()
    if reducer == 'SBB_SPELL_POISONAPPLE':
        enemy = make_player(raw=True, spells=[reducer], characters=[
            make_character(position=1, attack=reducer_attack, health=100)])
    else:
        enemy = make_player(raw=True, characters=[
            make_character(id=reducer, position=1, attack=reducer_attack, health=100)])
    fight(victim, enemy, limit=1)
    return victim, target


@pytest.mark.parametrize('reducer', REDUCERS)
def test_reducing_health_to_1_takes_the_damage_away_so_a_full_heal_gives_nothing_back(reducer):
    _, target = _hurt_then_reduced(reducer, make_character(position=1, attack=5, health=30), 10, 0)
    assert target.health == 1 and not target.dead

    Damage(reason=ActionReason.TEST, source=target, targets=[target], heal=-1).resolve()

    assert target.health == 1


@pytest.mark.parametrize('reducer', REDUCERS)
@pytest.mark.parametrize('golden', (False, True))
def test_tweedle_dee_reduced_to_1_health_after_being_hurt_makes_a_dum_with_1_health_as_its_attack(reducer, golden):
    # Card text: "Summon Tweedle Dum with my Attack and Health swapped" (golden: doubled). Dee is a hurt 20/40 left
    # at 1 Health; the 1 is his Health now, damage gone, so the Dum has 1 Attack (golden 2), not 15 (30).
    victim, dee = _hurt_then_reduced(
        reducer, make_character(id='SBB_CHARACTER_TWEEDLEDEE', position=1, attack=20, health=40, golden=golden),
        25, 1)

    assert dee.dead
    dum = victim.characters[1]
    factor = 2 if golden else 1
    assert dum is not None and dum.display_name == 'Tweedle Dum'
    assert (dum.attack, dum.health) == (1 * factor, 20 * factor)


def _bonus(kind, target, health):
    """A `kind` bonus of `health` on `target`, from a character of another player (only its giving matters)."""
    giver = make_player(raw=True, characters=[make_character(position=5)]).characters[5]
    action = (Support if kind == 'support' else Aura)(source=giver, health=health, targets=[target])
    action.execute()
    return action


def _reduced_with_bonus(reducer, kind):
    """A 5/10 with a +4 Health `kind` bonus (5/14), alone in slot 1, its Health then reduced to 1 by `reducer`.
    Returns (character, bonus)."""
    victim = make_player(raw=True, characters=[make_character(position=1, attack=5, health=10)],
                         treasures=["SBB_TREASURE_HERMES'BOOTS"])  # (attacks first)
    target = victim.characters[1]
    given = _bonus(kind, target, 4)
    assert target.health == 14
    if reducer == 'SBB_SPELL_POISONAPPLE':
        enemy = make_player(raw=True, spells=[reducer], characters=[make_character(position=1, attack=0, health=100)])
    else:
        enemy = make_player(raw=True, characters=[
            make_character(id=reducer, position=1, attack=0, health=100)])
    fight(victim, enemy, limit=1)
    assert target.health == 1 and not target.dead
    return target, given


@pytest.mark.parametrize('kind', ('support', 'aura'))
def test_after_rotten_appletree_a_bonus_that_ends_comes_off_the_1_health(kind):
    # A Court Wizard left 81/1 lost a Fairy Godmother's +4/+4 and died at 77/-3 (2026-12-16 fight 29).
    target, given = _reduced_with_bonus('SBB_CHARACTER_ROTTENAPPLETREE', kind)

    given.roll_back()

    assert target.dead


@pytest.mark.parametrize('kind', ('support', 'aura'))
def test_poison_apple_keeps_health_at_1_for_the_brawl_when_an_earlier_bonus_ends(kind):
    # The Nutcracker left 4/1 lost a Lady of the Lake's +4 Health and stayed 4/1 (2026-12-14 fight 9).
    target, given = _reduced_with_bonus('SBB_SPELL_POISONAPPLE', kind)

    given.roll_back()

    assert target.health == 1 and not target.dead


def test_after_poison_apple_a_later_bonus_adds_to_the_1_and_comes_off_again():
    target, _ = _reduced_with_bonus('SBB_SPELL_POISONAPPLE', 'aura')
    later = _bonus('support', target, 3)
    assert target.health == 4

    later.roll_back()

    assert target.health == 1 and not target.dead
