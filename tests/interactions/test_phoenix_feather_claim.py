import pytest

from sbbbattlesim import fight
from tests import make_character, make_player

FEATHER = 'SBB_TREASURE_PHOENIXFEATHER'
MIMIC = 'SBB_TREASURE_TREASURECHEST'
BOOTS = "SBB_TREASURE_HERMES'BOOTS"
HUMPTY = 'SBB_CHARACTER_HUMPTYDUMPTY'
PIG = 'SBB_CHARACTER_PIG'


def run(first_id, golden=False, treasures=(FEATHER,)):
    """
    My highest-Attack character (20/1, front row) dies first, then my Pig (10/10, back row), the new highest, dies to an
    enemy that attacks first and survives both trades. Returns the ids of my characters summoned during the fight.
    """
    summoned = []
    player = make_player(raw=True, treasures=list(treasures), characters=[
        make_character(id=first_id, position=1, attack=20, health=1, golden=golden),
        make_character(id=PIG, position=5, attack=10, health=10),
    ])
    enemy = make_player(raw=True, treasures=[BOOTS], characters=[
        make_character(position=1, attack=25, health=1000),
    ])

    def observer(kind, **data):
        if kind == 'summon' and data['character'].player is player:
            summoned.append(data['character'].id)

    fight(enemy, player, limit=-1, observer=observer)
    return summoned


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('treasures', ((FEATHER,), (FEATHER, MIMIC)), ids=('feather', 'feather+mimic'))
def test_a_highest_attack_character_that_cant_come_back_still_uses_the_feather_up(golden, treasures):
    """
    "The first time your highest Attack character dies, summon it." The Feather is spent on that death even when the
    character can't be summoned (Humpty Dumpty: "When I die, I can't be put back together again"), so nothing comes
    back, and the Pig, highest when it dies later, stays dead. Hatball Fork's ruling; no log has the case yet.
    """
    assert run(HUMPTY, golden=golden, treasures=treasures) == []


@pytest.mark.parametrize('treasures,copies', (((FEATHER,), 1), ((FEATHER, MIMIC), 2)), ids=('feather', 'feather+mimic'))
def test_only_the_first_death_of_the_highest_attack_character_is_returned(treasures, copies):
    """The ordinary case of the same rule: the first highest-Attack death comes back (twice with Mimic, room
    allowing), and the later death of the next highest doesn't."""
    first = 'SBB_CHARACTER_BLINDMOUSE'
    summoned = run(first, treasures=treasures)
    assert summoned == [first] * copies
    assert PIG not in summoned


def test_a_character_that_isnt_the_highest_when_it_dies_leaves_the_feather_for_the_highest():
    """Attack is compared at the moment of death: the Pig (10) dying first doesn't use the Feather while a 20-Attack
    character is alive, so the 20-Attack character comes back when it dies."""
    summoned = []
    player = make_player(raw=True, treasures=[FEATHER], characters=[
        make_character(id=PIG, position=1, attack=10, health=1),
        make_character(id='SBB_CHARACTER_BLINDMOUSE', position=5, attack=20, health=1),
    ])
    enemy = make_player(raw=True, treasures=[BOOTS], characters=[
        make_character(position=1, attack=25, health=1000),
    ])

    def observer(kind, **data):
        if kind == 'summon' and data['character'].player is player:
            summoned.append(data['character'].id)

    fight(enemy, player, limit=-1, observer=observer)
    assert summoned == ['SBB_CHARACTER_BLINDMOUSE']
