import logging
import random

import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player


@pytest.mark.parametrize('char', character_registry.filter())
def test_valid_character(char):
    char = character_registry[char.id]
    assert char.valid()
    assert char.display_name
    assert next(character_registry.filter(_lambda=lambda char_cls: char_cls.id != char.id and char_cls.display_name == char.display_name), True)


@pytest.mark.parametrize('attack', (True, False))
@pytest.mark.parametrize('golden', (True, False))
@pytest.mark.parametrize('char', character_registry.filter())
def test_character(char, attack, golden):
    logger = logging.getLogger(__name__)
    '''Run a combat, results dont matter. This will either crash or pass'''
    char = make_character(id=char.id, golden=golden)
    generic_char = make_character(position=7, tribes=[tribe.value for tribe in Tribe])
    player = make_player(
        raw=True,
        level=2,
        characters=[char, generic_char],
        treasures=['''SBB_TREASURE_HERMES'BOOTS'''] if attack else []
    )
    enemy = make_player(
        raw=True,
        characters=[make_character()],
        treasures=['''SBB_TREASURE_HERMES'BOOTS'''] if not attack else []
    )

    try:
        fight(player, enemy, limit=5)
    except:
        logger.error(f"{char['id']}")
        raise


SUPPORT_EXCLUSION = (
    'SBB_CHARACTER_RIVERWISHMERMAID',
    'SBB_CHARACTER_ELDERTREANT',
    'SBB_CHARACTER_BABAYAGA'
)


# TODO write tests that iterate over SUPPORT_EXCLUSION for sanitys sake

@pytest.mark.parametrize('golden', (True, False))
@pytest.mark.parametrize('horn', (True, False))
@pytest.mark.parametrize('char', character_registry.filter(_lambda=lambda char: char.support))
def test_support(char, golden, horn):
    '''Support units that apply buffs get tested to make sure that literally any buff is getting applied'''
    # Riverwish is a support but doesn't give stats so it won't be tested here
    if char.id in SUPPORT_EXCLUSION:
        return

    player = make_player(
        raw=True,
        characters=[
            make_character(id=char.id, position=7 if horn else 5, golden=golden),
            make_character(tribes=[tribe.value for tribe in Tribe])
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS''',
            "SBB_TREASURE_BANNEROFCOMMAND" if horn else '',
        ]
    )
    enemy = make_player(raw=True)
    fight(player, enemy, limit=0)

    assert player.characters[1], player.characters
    assert player.characters[1]._action_history[0], player.characters[1]._action_history
    assert player.characters[1]._action_history[0].reason == ActionReason.SUPPORT_BUFF, player.characters[1]._action_history[0]


class FakePlayer:
    stateful_effects = dict()
    id = "Fake"

    def register(self, *args, **kwargs):
        pass


@pytest.mark.parametrize('golden', (True, False))
@pytest.mark.parametrize('char', character_registry.filter(_lambda=lambda char: char.slay is True))
def test_slay(char, golden):
    '''Triggers a slay, checks success by measuring against a shadow assassin. Liable to fail in the future... '''

    player = make_player(
        raw=True,
        level=2,
        characters=[
            make_character(id=char.id, position=1, golden=golden),
            make_character(id="SBB_CHARACTER_SHADOWASSASSIN", position=7, golden=False, attack=2, health=1),
        ],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    enemy = make_player(
        raw=True,
        characters=[make_character(position=1, attack=0, health=1)],
    )
    fight(player, enemy, limit=-1)

    if char.id == '''SBB_CHARACTER_QUESTINGPRINCESS''' and golden:
        return

    assert (player.characters[7].attack, player.characters[7].health) == (3, 1)


@pytest.mark.parametrize('golden', (True, False))
@pytest.mark.parametrize('char', character_registry.filter(_lambda=lambda char: char.last_breath is True))
def test_last_breath(char, golden):
    '''Loads in every last breath and makes sure it triggers muerte'''
    last_breath = make_character(id=char.id, position=1, attack=0, health=1, golden=golden)
    player = make_player(
        raw=True,
        hero='SBB_HERO_MUERTE',
        characters=[last_breath],
    )
    enemy = make_player(
        raw=True,
        characters=[make_character(attack=50, health=50)],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    fight(player, enemy)

    assert player.hero.triggered


@pytest.mark.parametrize('golden', (True, False))
def test_baba_yaga(golden):
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SBB_CHARACTER_LANCELOT', position=1, attack=7 if golden else 4, health=1),
            make_character(id='SBB_CHARACTER_BABAYAGA', position=5, attack=0, health=1, golden=golden)
        ],
    )
    enemy = make_player(
        raw=True,
        characters=[make_character(attack=0, health=1)],
    )
    fight(player, enemy)

    if golden:
        assert player.characters[1].attack == 13
        assert player.characters[1].health == 7
    else:
        assert player.characters[1].attack == 8
        assert player.characters[1].health == 5


def test_soltak():
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SBB_CHARACTER_SOLTAKANCIENT', position=1, attack=0, health=1),
            make_character(id='PROTECTED', position=5)
        ],
    )
    enemy = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_BABYDRAGON', health=2)],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    fight(player, enemy)

    assert player.characters[5] is None
    assert player.characters[1] is not None


def test_trojan_donkey():
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SBB_CHARACTER_TROJANDONKEY', position=1, attack=1, health=2)
        ],
        level=3
    )
    enemy = make_player(
        raw=True,
        characters=[make_character()],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    fight(player, enemy)

    assert player.characters[2] is not None


def test_wombats_in_disguise():
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SBB_CHARACTER_WOMBATSINDISGUISE')
        ],
        level=3
    )
    enemy = make_player(
        raw=True,
        characters=[make_character()],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    fight(player, enemy)

    wombat_spawn = player.characters.get(1)

    assert wombat_spawn
    assert ActionReason.WOMBATS_IN_DISGUISE_BUFF in [r.reason for r in wombat_spawn._action_history]


def test_doombreath():
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SBB_CHARACTER_RIVERWISHMERMAID', position=5),
            make_character(id='SBB_CHARACTER_DOOMBREATH', health=2)
        ],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    enemy = make_player(
        raw=True,
        characters=[
            make_character(position=2),
            make_character(position=5),
            make_character(position=6),
            make_character(position=7),
        ],
    )
    fight(player, enemy, limit=1)

    for i in (2, 5, 6):
        assert enemy.characters[i] is None

    assert enemy.characters[7] is not None

    doombreath = player.characters[1]
    riverwish = player.characters[5]
    assert doombreath.attack == 4
    assert doombreath.health == 4

    buffs = [r for r in doombreath._action_history if r.source is riverwish and r.event is None]

    assert len(buffs) == 3
    assert sum([b.attack for b in buffs]) == 3
    assert sum([b.health for b in buffs]) == 3

@pytest.mark.parametrize('golden', (True, False))
def test_princesspea(golden):
    player = make_player(
        characters=[
            make_character(id="SPK_CHARACTER_PRINCESSPEA", position=1, golden=golden, health=4),
            make_character(id="SBB_CHARACTER_BABYROOT", position=5, health=3)
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(characters=[make_character(attack=5, health=1)])
    fight(player, enemy, limit=1)
    multi = 2 if golden else 1
    assert player.characters[5].health == 3 + 4 * multi;


def test_good_boy_buffs_the_time_flies_its_death_brought_out():
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_GOODBOY', attack=5, health=1, tribes=['good', 'animal'])],
        hand=[make_character(id='SBB_CHARACTER_LEAPFROG', attack=2, health=2, tribes=['good'])],
    )
    enemy = make_player(characters=[make_character(attack=5, health=50)])
    fight(player, enemy, limit=1)

    time_flies = player.characters[1]
    assert time_flies.id == 'SBB_CHARACTER_LEAPFROG'
    assert (time_flies.attack, time_flies.health) > (2, 2)


def test_southern_siren_copy_leaves_the_enemys_crown_behind():
    player = make_player(characters=[
        make_character(id='SBB_CHARACTER_LOBO', attack=50, health=50),
    ], spells=['SBB_SPELL_HERMESMAGICBEANS'])  # (so the Siren attacks first)
    enemy = make_player(
        characters=[make_character(id='SBB_CHARACTER_BLACKCAT', attack=2, health=2, tribes=['evil', 'animal'])],
        treasures=['SBB_TREASURE_CROWNOFATLAS'],
    )
    fight(player, enemy, limit=1)

    copy = next(char for char in player.valid_characters() if char.id == 'SBB_CHARACTER_BLACKCAT')
    assert (copy.attack, copy.health) == (1, 1)
    assert Tribe.GOOD not in copy.tribes


def test_polywoggle_leaves_its_cloak_buff_behind():
    class Mermaid(random.Random):
        def choice(self, seq):
            return next((x for x in seq if getattr(x, 'id', '') == 'SBB_CHARACTER_RIVERWISHMERMAID'), seq[0])

    player = make_player(
        level=3,
        characters=[
            make_character(position=1, attack=0, health=5),
            make_character(position=5, id='SBB_CHARACTER_POLYWOGGLE', attack=4, health=4, tribes=['animal']),
        ],
        treasures=['SBB_TREASURE_CLOAKOFTHEASSASSIN'],
        spells=['SBB_SPELL_HERMESMAGICBEANS'],
    )
    enemy = make_player(characters=[make_character(attack=0, health=1)])
    fight(player, enemy, limit=1, rng=Mermaid())

    mermaid = player.characters[5]
    assert (mermaid.id, mermaid.attack, mermaid.health) == ('SBB_CHARACTER_RIVERWISHMERMAID', 4, 8)
    front = player.characters[1]  # the Mermaid's support gives it Slay, so the Cloak buffs it
    assert (front.attack, front.health) == (3, 8)


def test_reduplicator_copies_tweedle_dum_with_its_stats():
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_TWEEDLEDEE', attack=11, health=4)],
        treasures=['SBB_TREASURE_REDUPLICATOR'],
    )
    enemy = make_player(characters=[make_character(attack=50, health=50)])
    fight(player, enemy, limit=1)

    dums = [(char.attack, char.health) for char in player.valid_characters()]
    assert dums == [(4, 11), (4, 11)]


@pytest.mark.parametrize('golden, slays', ((False, 5), (True, 7)))
def test_empress_pea_gets_a_supports_slay_ability_more_than_once(golden, slays):
    player = make_player(
        raw=True,
        characters=[
            make_character(position=1, id='SPK_CHARACTER_PRINCESSPEA', attack=10, health=10, golden=golden),
            make_character(position=5, id='SBB_CHARACTER_BABAYAGA', attack=0, health=5, golden=True),
        ],
    )
    pea = player.characters[1]
    assert len(list(pea.get('OnSlay'))) == (slays - 1) // 2  # each golden Baba Yaga trigger adds two slays


def test_jormungand_gains_once_for_its_own_slay_with_bad_moon():
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_WORLDSERPENT', attack=50, health=50)],
        treasures=['SBB_TREASURE_BADMOON'],
        spells=['SBB_SPELL_HERMESMAGICBEANS'],
    )
    enemy = make_player(characters=[make_character(attack=0, health=1)])
    fight(player, enemy, limit=1)

    jormungand = player.characters[1]
    assert (jormungand.attack, jormungand.health) == (71, 72)
