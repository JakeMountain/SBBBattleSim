import pytest

from tests import make_character, make_player


def next_to(slot):
    """The slots beside `slot` in its row (the front row is 1-4, the back row 5-7)."""
    row = range(1, 5) if slot <= 4 else range(5, 8)
    return {other for other in row if abs(other - slot) == 1}


@pytest.mark.parametrize('wraith, dying', [(w, d) for w in range(1, 8) for d in range(1, 8) if w != d])
@pytest.mark.parametrize('golden', (True, False))
def test_a_water_wraith_grows_when_a_character_next_to_it_dies(wraith, dying, golden):
    """"When a character next to me dies, I gain +1/+1 permanently" (+2/+2 golden): only the neighbours in its row."""
    player = make_player(characters=[
        make_character(id='SBB_CHARACTER_WATERWRAITH', position=wraith, attack=1, health=1, golden=golden),
        make_character(position=dying, attack=1, health=1),
    ])
    enemy = make_player()
    player.prepare_combat()
    player.opponent, enemy.opponent = enemy, player
    victim = player.characters[dying]

    victim.dead = True
    player.despawn(victim)

    grown = 2 if golden else 1
    expected = 1 + grown if dying in next_to(wraith) else 1
    assert (player.characters[wraith].attack, player.characters[wraith].health) == (expected, expected)
