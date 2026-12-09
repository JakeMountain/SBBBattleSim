from sbbbattlesim import fight
from tests import make_character, make_player


def test_mittens_phoenixfeather():
    player = make_player(
        characters=[
            make_character(position=1, attack=500, health=1),
            make_character(position=5, attack=1, health=1),
        ],
        treasures=['SBB_TREASURE_PHOENIXFEATHER']
    )
    enemy = make_player(
        characters=[make_character(attack=1, health=1)],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''', "SBB_TREASURE_EXPLODINGMITTENS"]
    )
    result = fight(player, enemy, limit=-1)

    # The 1/1 and the 500/1 trade and die together (action.die_together): the feather brings back the 500/1, the
    # highest Attack character that died, and then the Mittens' 1 damage to every enemy kills it and the 1/1 in slot
    # 5. (When the attacker's death was played out first, the 500/1 lay dead on the board, uncounted, while the
    # Mittens killed the 1/1; the 1/1 then counted as the highest Attack and was brought back instead.)
    assert all(char is None for char in player.characters.values())
    assert result.win_id is None


