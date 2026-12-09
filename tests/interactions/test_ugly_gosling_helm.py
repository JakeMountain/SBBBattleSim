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


def test_helm_tie_is_random():
    # A real fight (Soltak Ancient 0/46, Baby Root 0/6 and others all at 0 attack) had Baby Root buffed, not the
    # leftmost, so a tie is a random choice among them, whatever their health or slot
    seen = set()
    for _ in range(150):
        slots = buffed_slots(board(46, 36, 6))
        assert len(slots) == 1
        seen.update(slots)
    assert seen == {1, 2, 3}
