from sbbbattlesim import fight
from tests import make_character, make_player


def test_robin_wood_acts_before_ugly_gosling_helm():
    """Fixture fight 9: Robin Wood's +7 goes to the weakest, then the Helm's +10/+10 to the (new) weakest."""
    player = make_player(
        raw=True,
        characters=[
            make_character(position=1, attack=3, health=3),
            make_character(position=2, attack=4, health=4),
            make_character(id='SBB_CHARACTER_ROBINWOOD', position=5, attack=7, health=10),
        ],
        treasures=['SBB_TREASURE_HELMOFTHEUGLYGOSLING'],
    )
    enemy = make_player(raw=True, characters=[make_character(attack=1, health=100)])
    fight(player, enemy, limit=0)

    assert (player.characters[1].attack, player.characters[1].health) == (10, 3)
    assert (player.characters[2].attack, player.characters[2].health) == (14, 14)


def _stats_when_dragon_attacks(treasure, spells=()):
    seen = []

    def observer(kind, **details):
        if kind == 'attack':
            seen.append({c.position: (c.attack, c.health) for c in player.valid_characters()})

    player = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_LIGHTNINGDRAGON', position=5, attack=10, health=1)],
        treasures=[treasure],
        spells=list(spells),
    )
    enemy = make_player(raw=True, characters=[make_character(attack=1, health=100)])
    fight(player, enemy, limit=0, observer=observer)
    return seen


def test_lightning_dragon_attacks_after_treasures():
    """The Dragon's bonus attack at the start of the brawl comes after Jack's Jumping Beans / the Helm."""
    assert _stats_when_dragon_attacks("SBB_TREASURE_JACK'SJUMPINGBEANS")[0][5] == (14, 5)
    assert _stats_when_dragon_attacks('SBB_TREASURE_HELMOFTHEUGLYGOSLING')[0][5] == (20, 11)


def test_lightning_dragon_attacks_after_start_of_brawl_spells():
    """A Lightning Bolt cast at the start of the brawl kills the back character before the flying Dragon picks a target."""
    defenders = []

    def observer(kind, **details):
        if kind == 'attack':
            defenders.append(details['defender'].position)

    player = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_LIGHTNINGDRAGON', position=5, attack=10, health=1)],
        spells=['SBB_SPELL_LIGHTNINGBOLT'],
    )
    enemy = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=100),
        make_character(position=5, attack=1, health=5),
    ])
    fight(player, enemy, limit=0, observer=observer)

    assert defenders == [1]
