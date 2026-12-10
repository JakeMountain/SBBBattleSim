from sbbbattlesim import fight
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player


def test_burning_tree():
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SBB_CHARACTER_BURNINGTREE', position=1, attack=5, health=20, tribes=[Tribe.EVIL, Tribe.TREANT]),
            make_character(id='SBB_CHARACTER_KINGTREE', position=2, attack=0, health=20,
                           tribes=[Tribe.EVIL, Tribe.TREANT])
        ],
    )
    enemy = make_player()
    fight(player, enemy, limit=0)

    burning_tree = player.characters[1]

    assert burning_tree.attack == 25
    assert burning_tree.health == 40


def test_burning_tree_echowoood():
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SBB_CHARACTER_BURNINGTREE', position=1, attack=5, health=20, tribes=[Tribe.EVIL, Tribe.TREANT]),
            make_character(id='SBB_CHARACTER_KINGTREE', position=2, attack=0, health=20,
                           tribes=[Tribe.EVIL, Tribe.TREANT]),
            make_character(id='SBB_CHARACTER_ECHOWOODSHAMBLER', position=7, attack=10, health=10)
        ],
    )
    enemy = make_player()
    fight(player, enemy, limit=0)

    burning_tree = player.characters[1]
    echowood = player.characters[7]

    assert burning_tree.attack == 25
    assert burning_tree.health == 40
    assert echowood.attack == 50
    assert echowood.health == 30



def test_burning_tree_debuff_is_not_doubled():
    # Shrivel's -12/-12 on a Burn Beard is a plain -12/-12 (a real game: golden 27/63 went to 15/51)
    for golden, attack, health in ((False, 27, 63), (True, 27, 63)):
        player = make_player(
            raw=True,
            characters=[
                make_character(id='SBB_CHARACTER_BURNINGTREE', position=1, attack=attack, health=health, golden=golden,
                               tribes=[Tribe.EVIL, Tribe.TREANT]),
            ],
        )
        enemy = make_player(
            raw=True,
            characters=[make_character(id='SBB_CHARACTER_SHEEP', position=1)],
            spells=['SBB_SPELL_ENFEEBLEMENT'],
        )
        fight(enemy, player, limit=0)

        burning_tree = player.characters[1]
        assert (burning_tree.attack, burning_tree.health) == (attack - 12, health - 12)


class _LowestSlot:
    """Random choices that always pick the lowest slot."""
    def choice(self, seq):
        return min(seq, key=lambda char: char.position)

    def sample(self, seq, k):
        return list(seq)[:k]


def test_echowood_does_not_copy_a_debuff():
    """Like Burn Beard (above), Echowood answers gains only: an ally's -12/-12 is not copied, and not mirrored either."""
    player = make_player(
        raw=True,
        characters=[
            make_character(id='', position=1, attack=30, health=30),
            make_character(id='SBB_CHARACTER_ECHOWOODSHAMBLER', position=7, attack=10, health=10),
        ],
    )
    enemy = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_SHEEP', position=1)],
        spells=['SBB_SPELL_ENFEEBLEMENT'],
    )
    fight(enemy, player, limit=0, rng=_LowestSlot())

    assert (player.characters[1].attack, player.characters[1].health) == (18, 18)
    assert (player.characters[7].attack, player.characters[7].health) == (10, 10)
