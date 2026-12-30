import pytest

from sbbbattlesim import fight
from tests import make_character, make_player


@pytest.mark.parametrize('golden', (True, False))
def test_romeo_summons_dead_juliet(golden):
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=6, attack=1, health=1, golden=golden),
            make_character(id='SBB_CHARACTER_JULIET', attack=7, health=7, position=2),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(attack=7, health=8)],
    )
    juliet = player.characters[2]
    fight(player, enemy, limit=2)


    final_stats = (21, 21) if golden else (14, 14)
    assert (player.characters[6].attack, player.characters[6].health) == final_stats
    assert player.characters[6].id == juliet.id


def test_romeo_summons_dead_juliet():
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=5, attack=1, health=1),
            make_character(id='SBB_CHARACTER_JULIET', attack=7, health=7, position=1),
        ],
    )
    enemy = make_player(
        characters=[make_character(id="SBB_CHARACTER_DOOMBREATH", attack=7, health=7)],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )

    fight(player, enemy, limit=2)

    assert player.characters[5].id == 'SBB_CHARACTER_JULIET'
    assert player.characters[1] is None


def test_romeo_summons_dead_juliet_with_mihri():
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=5, attack=2, health=3),
            make_character(id='SBB_CHARACTER_JULIET', attack=2, health=3, position=1),
        ],
        hero='SBB_HERO_KINGLION',
        mihri_buff=1,
        raw=True
    )
    enemy = make_player(
        raw=True,
        characters=[make_character(id="SBB_CHARACTER_DOOMBREATH", attack=7, health=7)],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    fight(player, enemy, limit=1)

    juliet = player.characters[5]
    assert juliet.attack == 9
    assert juliet.health == 10
    assert player.characters[1] is None


def test_romeo_doesnt_summon_anything():
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=6, attack=1, health=1),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(attack=7, health=8)],
    )
    juliet = player.characters[2]
    fight(player, enemy, limit=2)


    assert player.characters[6] is None


def test_two_romeo_summons_one_dead_juliet():
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=3, attack=1, health=1),
            make_character(id='SBB_CHARACTER_ROMEO', position=7, attack=1, health=1),
            make_character(id='SBB_CHARACTER_JULIET', attack=7, health=7, position=2),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(attack=7, health=8)],
    )
    juliet = player.characters[2]
    fight(player, enemy, limit=2)


    assert (player.characters[3].attack, player.characters[3].health) == (14, 14)
    assert player.characters[3].id == juliet.id


def test_two_romeo_summons_dead_juliet_alot():
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=3, attack=1, health=1),
            make_character(id='SBB_CHARACTER_ROMEO', position=7, attack=1, health=1),
            make_character(id='SBB_CHARACTER_JULIET', attack=7, health=7, position=2),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(attack=50, health=50)],
    )
    juliet = player.characters[2]
    fight(player, enemy, limit=4)


    assert (player.characters[7].attack, player.characters[7].health) == (21, 21)
    assert player.characters[7].id == juliet.id


def test_romeo_muerte_summons_dead_juliet():
    player = make_player(
        hero="SBB_HERO_MUERTE",
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=2, attack=1, health=1),
            make_character(id='SBB_CHARACTER_JULIET', attack=7, health=7, position=1),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        characters=[make_character(attack=7, health=8)],
    )
    juliet = player.characters[1]
    fight(player, enemy, limit=2)


    assert (player.characters[2].attack, player.characters[2].health) == (14, 14)
    assert player.characters[2].id == juliet.id
    assert (player.characters[3].attack, player.characters[3].health) == (14, 14)
    assert player.characters[3].id == juliet.id


@pytest.mark.parametrize('attackfirst', (True, False))
def test_romeo_always_summons_juliet(attackfirst):
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=5, attack=1, health=1),
            make_character(id='SBB_CHARACTER_JULIET', attack=7, health=7, position=1),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS''' if not attackfirst else ''
        ]
    )
    enemy = make_player(
        characters=[make_character(id="SBB_CHARACTER_WRETCHEDMUMMY", attack=7, health=7)],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS''' if attackfirst else ''
        ]
    )

    fight(player, enemy, limit=2)

    assert player.characters[5].id == 'SBB_CHARACTER_JULIET'
    assert player.characters[1] is None


BACK_ROW = 7


@pytest.mark.parametrize('lender, there, here', [
    # what the board lends a Juliet in slot 1, and one in slot 7
    (dict(treasures=['SBB_TREASURE_SWORDOFFIREANDICE']), (0, 6), (6, 0)),
    (dict(treasures=['SBB_TREASURE_FOUNTAINOFYOUTH']), (1, 1), (1, 1)),
    (dict(treasures=['SBB_TREASURE_WHIRLINGBLADES']), (15, 0), (0, 0)),  # (The Singing Sword: the front row)
    (dict(treasures=['SBB_TREASURE_SURGINGSTONE']), (3, 0), (3, 0)),  # (Three of Swords)
    (dict(hero='SBB_HERO_SIRPIPS-A-LOT'), (0, 2), (0, 0)),  # (Jack's Giant: the front row)
    (dict(), (0, 0), (0, 0)),
], ids=('sword_of_fire_and_ice', 'fountain', 'singing_sword', 'three_of_swords', 'jacks_giant', 'nothing'))
@pytest.mark.parametrize('golden_romeo', (False, True))
@pytest.mark.parametrize('own', ((7, 7), (20, 11)))
def test_juliet_comes_back_with_her_own_stats_and_what_the_board_lends_her_there(lender, there, here, golden_romeo,
                                                                                own):
    """What lent her stats where she died lends them again where she stands now, once. What she has herself, she keeps
    (TO-045: 2026-12-23, a 9/15 Juliet of 7/7 came back 7/7, +14/+14, +8/+2)."""
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ROMEO', position=BACK_ROW, attack=1, health=1, golden=golden_romeo,
                           tribes=['good', 'royal']),
            make_character(id='SBB_CHARACTER_JULIET', position=1, attack=own[0] + there[0], health=own[1] + there[1],
                           tribes=['good', 'royal']),
        ], **lender)
    enemy = make_player(characters=[make_character(position=position, attack=500, health=5000)
                                    for position in (1, 2)], spells=['SBB_SPELL_HERMESMAGICBEANS'])
    fight(player, enemy, limit=2)

    juliet = player.characters[BACK_ROW]
    romeo = 14 if golden_romeo else 7
    assert juliet.id == 'SBB_CHARACTER_JULIET'
    assert (juliet.attack, juliet.max_health) == (own[0] + here[0] + romeo, own[1] + here[1] + romeo)


@pytest.mark.parametrize('rules, came_back', (((), (13, 7)), (('juliet-keeps-lent',), (13, 13))),
                         ids=('now', 'before_the_change'))
def test_a_fight_from_before_the_change_lets_juliet_keep_what_she_was_lent(rules, came_back):
    player = make_player(
        old_rules=rules, treasures=['SBB_TREASURE_SWORDOFFIREANDICE'],
        characters=[make_character(id='SBB_CHARACTER_ROMEO', position=BACK_ROW, attack=1, health=1),
                    make_character(id='SBB_CHARACTER_JULIET', position=1, attack=7, health=13)])
    enemy = make_player(characters=[make_character(position=position, attack=500, health=5000)
                                    for position in (1, 2)], spells=['SBB_SPELL_HERMESMAGICBEANS'])
    fight(player, enemy, limit=2)

    juliet = player.characters[BACK_ROW]
    assert (juliet.attack - 7, juliet.max_health - 7) == came_back  # (Romeo's +7/+7 and the Sword's there)
