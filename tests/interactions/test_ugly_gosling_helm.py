import pytest

from sbbbattlesim import fight
from tests import make_character, make_player


def board(*healths):
    return [make_character(id='', attack=0, health=health, position=i + 1) for i, health in enumerate(healths)]


def buffed_slots(characters, treasures=None):
    player = make_player(raw=True, characters=characters, treasures=treasures or ['SBB_TREASURE_HELMOFTHEUGLYGOSLING'])
    enemy = make_player(raw=True, characters=[make_character(id='', attack=0, health=1)])
    fight(player, enemy, limit=0)
    return [position for position, char in player.characters.items() if char is not None and char.attack == 10]


def test_helm_buffs_lowest_attack():
    characters = board(5, 5, 5)
    for char in characters:
        char['attack'] = 3
    characters[1]['attack'] = 0
    assert buffed_slots(characters) == [2]


# "Your weakest / strongest character" in the game breaks ties on Attack by cost (the cheapest weakest, the dearest
# strongest); only a tie in both is left to chance. Likely, from two logged fights (Helm: Baby Root, cost 2, over Soltak
# Ancient, cost 4, and Rotten Appletree, cost 5; Robin Wood's debuff: a cost-6 Jormungand over a cost-2 Frog Prince).
@pytest.mark.parametrize('costs,cheapest_slot', (
    ((4, 5, 2), 3),   # the real fight: the cheapest is neither the leftmost nor the lowest in Health
    ((2, 4, 5), 1),
    ((5, 2, 4), 2),
))
def test_helm_buffs_the_cheapest_of_the_weakest(costs, cheapest_slot):
    characters = board(46, 36, 6)
    for char, cost in zip(characters, costs):
        char['cost'] = cost
    assert buffed_slots(characters) == [cheapest_slot]


def test_helm_and_robin_wood_pick_their_weakest_the_same_way():
    """Robin Wood's +7 goes to your weakest, the Helm's +10 to your weakest: the same character on a tie."""
    characters = [
        make_character(position=1, attack=0, health=20, cost=5),
        make_character(position=2, attack=0, health=9, cost=2),
        make_character(position=3, attack=0, health=15, cost=4),
    ]
    with_helm = make_player(raw=True, characters=[dict(c) for c in characters],
                            treasures=['SBB_TREASURE_HELMOFTHEUGLYGOSLING'])
    with_robin = make_player(raw=True, characters=[dict(c) for c in characters] + [
        make_character(id='SBB_CHARACTER_ROBINWOOD', position=5, attack=7, health=10, cost=5)])
    enemy = make_player(raw=True, characters=[make_character(id='', attack=0, health=100)])
    enemy2 = make_player(raw=True, characters=[make_character(id='', attack=0, health=100)])
    fight(with_helm, enemy, limit=0)
    fight(with_robin, enemy2, limit=0)

    helmed = [pos for pos, char in with_helm.characters.items() if char is not None and char.attack == 10]
    boosted = [pos for pos, char in with_robin.characters.items() if char is not None and pos <= 3 and char.attack == 7]
    assert helmed == boosted == [2]


def test_robin_wood_debuffs_the_dearest_of_the_strongest():
    robin = make_player(raw=True, characters=[make_character(id='SBB_CHARACTER_ROBINWOOD', position=5, attack=7, health=10)])
    enemy = make_player(raw=True, characters=[
        make_character(id='', position=1, attack=20, health=10, cost=2),
        make_character(id='', position=2, attack=20, health=10, cost=6),
        make_character(id='', position=3, attack=20, health=10, cost=3),
    ])
    fight(robin, enemy, limit=0)

    assert [enemy.characters[pos].attack for pos in (1, 2, 3)] == [20, 13, 20]
