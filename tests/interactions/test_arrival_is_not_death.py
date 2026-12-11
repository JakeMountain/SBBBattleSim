import pytest

from sbbbattlesim import fight
from sbbbattlesim.characters import registry as character_registry
from tests import make_character, make_player


@pytest.mark.parametrize('seed', range(20))
def test_a_returned_character_whose_only_health_is_lent_comes_back_alive(seed):
    """
    Arriving isn't dying. A Big Pig arrives under Moonsong Horn (+1/+1), so 4/4 of which 1 Health is the Horn's.
    Rotten Appletree cuts it to 1 when it attacks: all its Health is now the Horn's. It dies and Phoenix Feather brings
    it back. On its way in its lent stats come off (Health 0 for a moment) and go back on: it arrives at 4/1, alive,
    and stays on the board (shared log 0e4ee183 sd88f fight 14: an Echowood came back at 141/1 this way and fought on;
    the simulator had left it marked dead, and swept it off at the next resolve).
    """
    import random
    random.seed(seed)
    player = make_player(raw=True, characters=[make_character(attack=1, health=50, position=5)],
                         treasures=['SBB_TREASURE_PHOENIXFEATHER', 'SBB_TREASURE_POWERGEM'])
    pig = character_registry['SBB_CHARACTER_PIGGY'].new(player=player, position=1, golden=False)
    player.summon(1, [pig])
    assert (pig.attack, pig.health) == (4, 4)
    enemy = make_player(raw=True, characters=[
        make_character(id='SBB_CHARACTER_ROTTENAPPLETREE', attack=0, health=500, position=1),
        make_character(attack=1, health=500, position=5),
    ])
    fight(player, enemy, limit=2)

    feather = next(t for t in player.treasures if t.id == 'SBB_TREASURE_PHOENIXFEATHER')
    if not feather.triggered:
        pytest.skip('the Pig did not die in the first two attacks with this seed')
    assert player.characters[1] is pig
    assert (pig.attack, pig.health) == (4, 1)
    assert not pig.dead
    assert pig in player.valid_characters()
