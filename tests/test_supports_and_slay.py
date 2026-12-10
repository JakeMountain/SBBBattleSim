"""
What a Support gives (stats, abilities, and what Evil Eye / Empress Pea make of them), and what depends on a character
having Slay when it can gain or lose it in place.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnStart
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

BEANS = '''SBB_TREASURE_HERMES'BOOTS'''  # (the first player attacks first)
EVIL_EYE = 'SBB_TREASURE_HELMOFCOMMAND'
MIMIC = 'SBB_TREASURE_TREASURECHEST'
CLOAK = 'SBB_TREASURE_CLOAKOFTHEASSASSIN'


def support_itr(evil_eye, mimic):
    """Evil Eye doubles a Support's bonuses; Mimic adds one more copy of that (hypothesis for the stacking)."""
    return (3 if mimic else 2) if evil_eye else 1


def arrive_at_start(player, *arrivals, priority=-999):
    """Summons characters (card id, position, golden) as the fight starts: a support arriving applies its bonus."""
    class Arrive(OnStart):
        def handle(self, *args, **kwargs):
            for char_id, position, golden in arrivals:
                char = character_registry[char_id].new(player=self.source, position=position, golden=golden)
                self.source.summon(position, [char])

    player.register(Arrive, priority=priority)


def leave_at_start(player, position):
    class Leave(OnStart):
        def handle(self, *args, **kwargs):
            self.source.despawn(self.source.characters[position])

    player.register(Leave, priority=-9999)


def stats(char):
    return char.attack, char.health


# What each stat support gives, from the card text (regular; golden doubles it)
STAT_SUPPORTS = (
    ('SBB_CHARACTER_BABYROOT', 0, 3),
    ('SBB_CHARACTER_MADMADAMMIM', 3, 0),
    ('SBB_CHARACTER_GRUMBLEGORE', 10, 0),
    ('SBB_CHARACTER_THEGREENKNIGHT', 0, 10),
    ('SBB_CHARACTER_LADYOFTHELAKE', 0, 4),
    ('SBB_CHARACTER_MAGEMASTER', 4, 0),
)


@pytest.mark.parametrize('mimic', (False, True))
@pytest.mark.parametrize('evil_eye', (False, True))
@pytest.mark.parametrize('pea_golden', (False, True))
@pytest.mark.parametrize('support_golden', (False, True))
@pytest.mark.parametrize('support_id, attack, health', STAT_SUPPORTS)
def test_empress_pea_gets_a_supports_stats_twice_golden_three_times(
        support_id, attack, health, support_golden, pea_golden, evil_eye, mimic):
    player = make_player(
        characters=[make_character(id='SPK_CHARACTER_PRINCESSPEA', position=2, attack=10, health=10,
                                   golden=pea_golden)],
        treasures=[EVIL_EYE if evil_eye else '', MIMIC if mimic else ''],
    )
    arrive_at_start(player, (support_id, 6, support_golden))
    fight(player, make_player(characters=[make_character(attack=0, health=1)]), limit=0)

    given = (2 if support_golden else 1) * support_itr(evil_eye, mimic) * (3 if pea_golden else 2)
    assert stats(player.characters[2]) == (10 + attack * given, 10 + health * given)


def slay_triggers(riverwish_golden, baba, evil_eye, mimic, pea_golden):
    """
    Riverwish's Slay reaches the supported character `copies` times (Evil Eye, Pea). Each time it slays, every
    Baba Yaga copy it was given triggers its Slay again (once more for Baba, twice for golden Baba).
    """
    copies = support_itr(evil_eye, mimic) * ((3 if pea_golden else 2) if pea_golden is not None else 1)
    baba_copies = copies
    extra = 0 if baba is None else (2 if baba else 1) * baba_copies
    return copies * (1 + extra)


@pytest.mark.parametrize('mimic', (False, True))
@pytest.mark.parametrize('evil_eye', (False, True))
@pytest.mark.parametrize('baba', (None, False, True), ids=('no_baba', 'baba', 'golden_baba'))
@pytest.mark.parametrize('holder', (None, False, True), ids=('plain', 'pea', 'golden_pea'))
@pytest.mark.parametrize('riverwish_golden', (False, True))
def test_a_slay_given_by_a_support_is_given_as_many_times_as_the_holder_gets_support_bonuses(
        riverwish_golden, holder, baba, evil_eye, mimic):
    holder_id = 'SBB_CHARACTER_BLACKCAT' if holder is None else 'SPK_CHARACTER_PRINCESSPEA'
    player = make_player(
        characters=[make_character(id=holder_id, position=2, attack=10, health=10, golden=bool(holder))],
        treasures=[BEANS, EVIL_EYE if evil_eye else '', MIMIC if mimic else ''],
    )
    arrivals = [('SBB_CHARACTER_RIVERWISHMERMAID', 5, riverwish_golden)]
    if baba is not None:
        arrivals.append(('SBB_CHARACTER_BABAYAGA', 6, baba))
    arrive_at_start(player, *arrivals)
    enemy = make_player(characters=[make_character(attack=0, health=1)])
    fight(player, enemy, limit=1)

    triggers = slay_triggers(riverwish_golden, baba, evil_eye, mimic, holder)
    # (the health: Baba Yaga's own support bonus is Attack; Pea's Last Breath doesn't come into it)
    assert player.characters[2].health == 10 + triggers * (2 if riverwish_golden else 1)


def test_empress_pea_with_riverwish_and_golden_baba_slays_ten_times():
    """Player.log 2026-12-08, fight 15 round 16: ten Slay effects, each +1/+1 (and Bad Moon's +1/+2, Jormungand's +20/+20)."""
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SPK_CHARACTER_PRINCESSPEA', position=2, attack=10, health=10),
            make_character(id='SBB_CHARACTER_RIVERWISHMERMAID', position=5, attack=4, health=8),
            make_character(id='SBB_CHARACTER_BABAYAGA', position=6, attack=6, health=12, golden=True),
            make_character(id='SBB_CHARACTER_WORLDSERPENT', position=3, attack=20, health=20),
        ],
        treasures=[BEANS, 'SBB_TREASURE_BADMOON'],
    )
    enemy = make_player(characters=[make_character(attack=0, health=1)])
    fight(player, enemy, limit=1)

    assert stats(player.characters[2]) == (10 + 10 + 10, 10 + 10 + 20)  # Riverwish +1/+1, Bad Moon +1/+2, ten times
    assert stats(player.characters[3]) == (20 + 10 * 20, 20 + 10 * 20)


@pytest.mark.parametrize('golden', (False, True))
def test_jormungand_does_not_react_to_the_slay_riverwish_gave_it(golden):
    # Its own slay (given by a Riverwish) is Jormungand's "Slay: +20/+20", not "another one of your characters"
    player = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_WORLDSERPENT', position=2, attack=20, health=20, golden=golden),
                    make_character(id='SBB_CHARACTER_RIVERWISHMERMAID', position=5, attack=4, health=8)],
        treasures=[BEANS],
    )
    enemy = make_player(characters=[make_character(attack=0, health=1)])
    fight(player, enemy, limit=1)

    # Slay: its own +20 (+40), Riverwish's +1/+1 once; the Riverwish's slay is not another character's slay
    big = 40 if golden else 20
    assert stats(player.characters[2]) == (20 + big + 1, 20 + big + 1)


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('horn', (False, True))
@pytest.mark.parametrize('evil_eye', (False, True))
@pytest.mark.parametrize('pea', (False, True))
def test_heartwood_elder_supports_the_treants_in_front_of_it_permanently(golden, horn, evil_eye, pea):
    treant = [Tribe.TREANT.value]
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ELDERTREANT', position=7 if horn else 5, attack=5, health=7,
                           golden=golden, tribes=['good', 'treant']),
            make_character(id='SPK_CHARACTER_PRINCESSPEA' if pea else '', position=1, attack=1, health=1,
                           tribes=treant),
            make_character(position=2, attack=1, health=1),  # (not a Treant)
        ],
        treasures=['SBB_TREASURE_BANNEROFCOMMAND' if horn else '', EVIL_EYE if evil_eye else ''],
    )
    fight(player, make_player(characters=[make_character(attack=0, health=1)]), limit=0)

    gain = (4 if golden else 2) * (2 if evil_eye else 1) * ((2 if pea else 1))
    assert stats(player.characters[1]) == (1 + gain, 1 + gain)
    assert stats(player.characters[2]) == (1, 1)


@pytest.mark.parametrize('position', (1, 2, 3, 4))
def test_heartwood_elder_in_the_front_row_supports_nobody(position):
    player = make_player(
        characters=[
            make_character(id='SBB_CHARACTER_ELDERTREANT', position=position, attack=5, health=7,
                           tribes=['good', 'treant']),
            make_character(position=3 if position == 4 else 4, attack=1, health=1, tribes=['treant']),
        ],
        treasures=['SBB_TREASURE_BANNEROFCOMMAND'],
    )
    fight(player, make_player(characters=[make_character(attack=0, health=1)]), limit=0)

    assert stats(player.characters[position]) == (5, 7)
    assert stats(player.characters[3 if position == 4 else 4]) == (1, 1)


def test_heartwood_elders_stats_stay_when_it_leaves():
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_ELDERTREANT', position=5, attack=5, health=7,
                                   tribes=['good', 'treant']),
                    make_character(position=1, attack=1, health=1, tribes=['treant'])],
    )
    leave_at_start(player, 5)
    fight(player, make_player(characters=[make_character(attack=0, health=1)]), limit=0)

    assert stats(player.characters[1]) == (3, 3)


def test_a_siren_copy_keeps_what_heartwood_gave_for_good():
    player = make_player(characters=[make_character(id='SBB_CHARACTER_LOBO', attack=50, health=50)],
                         spells=['SBB_SPELL_HERMESMAGICBEANS'])
    enemy = make_player(
        characters=[make_character(id='SBB_CHARACTER_ELDERTREANT', position=5, attack=5, health=7,
                                   tribes=['good', 'treant']),
                    make_character(id='SBB_CHARACTER_BLACKCAT', position=1, attack=1, health=1,
                                   tribes=['evil', 'treant'])],
    )
    fight(player, enemy, limit=1)

    copy = next(char for char in player.valid_characters() if char.id == 'SBB_CHARACTER_BLACKCAT')
    assert stats(copy) == (3, 3)


SLAY_CHARACTERS = character_registry.filter(_lambda=lambda char: char.slay is True)


@pytest.mark.parametrize('mimic', (False, True))
@pytest.mark.parametrize('char', SLAY_CHARACTERS, ids=lambda char: char.id)
def test_cloak_of_the_assassin_buffs_whatever_has_slay_when_it_arrives(char, mimic):
    player = make_player(characters=[make_character(position=1, attack=1, health=1)],
                         treasures=[CLOAK, MIMIC if mimic else ''])
    arrive_at_start(player, (char.id, 2, False))
    fight(player, make_player(characters=[make_character(attack=0, health=1)]), limit=0)

    arrived = player.characters[2]
    unbuffed = char._attack, char._health
    assert (arrived.attack - unbuffed[0], arrived.health - unbuffed[1]) == ((6 if mimic else 3),) * 2
    assert stats(player.characters[1]) == (1, 1)


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('mimic', (False, True))
def test_cloak_of_the_assassin_buffs_the_royals_cursed_throne_gives_slay_to(mimic, golden):
    player = make_player(characters=[make_character(position=1, attack=1, health=1, tribes=['royal'])],
                         treasures=['SBB_TREASURE_CURSEDTHRONE', CLOAK, MIMIC if mimic else ''])
    arrive_at_start(player, ('SBB_CHARACTER_PRINCESSPEEP', 2, golden))
    fight(player, make_player(characters=[make_character(attack=0, health=1)]), limit=0)

    peep = player.characters[2]
    assert Tribe.ROYAL in peep.tribes
    assert peep.attack - character_registry['SBB_CHARACTER_PRINCESSPEEP']._attack * (2 if golden else 1) == \
        (6 if mimic else 3)


@pytest.mark.parametrize('golden', (False, True))
def test_cloak_of_the_assassin_comes_off_when_the_character_loses_its_slay(golden):
    """A raw board lists the stats the characters have: the Cloak's +3/+3 is in the front character's."""
    player = make_player(
        raw=True,
        characters=[make_character(position=1, attack=4, health=4),
                    make_character(id='SBB_CHARACTER_RIVERWISHMERMAID', position=5, attack=4, health=8,
                                   golden=golden)],
        treasures=[CLOAK],
    )
    leave_at_start(player, 5)
    fight(player, make_player(characters=[make_character(attack=0, health=1)]), limit=0)

    assert stats(player.characters[1]) == (1, 1)


def test_cloak_of_the_assassin_comes_off_when_the_riverwish_that_arrived_and_gave_the_slay_dies():
    player = make_player(
        characters=[make_character(position=1, attack=1, health=1)],
        treasures=[CLOAK],
    )
    arrive_at_start(player, ('SBB_CHARACTER_RIVERWISHMERMAID', 5, False), priority=-999)
    leave_at_start(player, 5)  # (after the arrival: it starts out with the Cloak, then loses it)
    fight(player, make_player(characters=[make_character(attack=0, health=1)]), limit=0)
    assert stats(player.characters[1]) == (1, 1)
