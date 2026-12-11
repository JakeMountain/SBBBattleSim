"""
Scion of the Storm: "+2/+2 for each spell you have cast this game" (golden +4/+4). A Scion on the board already shows
it; a Scion that arrives mid-fight (out of a Captain Croc, a summon) gets it as it arrives, so it needs the count.

The count comes in the input (`spells_cast`) when it is known: the tracker counts your casts in the log, and that
count is exact (2026-12-10 Sphinx game: four Scions that came out of Crocs counted 56, 59, 75 and 94 spells, each the
log's `CastSpell` lines). When it isn't given (an opponent's), it is worked out from the board's Scions, which only
bounds it from above: a Scion's stats include what it gained itself.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from tests import make_character, make_player

SCION = 'SBB_CHARACTER_THEGREATANDPOWERFUL'
CROC = 'SBB_CHARACTER_CAPTAINCROC'
FILLER = 'SBB_CHARACTER_BABYROOT'
BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''


def scion(count, golden, own_attack=0, own_health=0, position=7):
    """A Scion on the board after `count` spells, with stats of its own on top of its card's."""
    per_spell = 4 if golden else 2
    base = 4 if golden else 2
    return make_character(id=SCION, attack=base + own_attack + per_spell * count,
                          health=base + own_health + per_spell * count, golden=golden, tribes=['mage'],
                          position=position)


class SummonANewScion(OnDeath):
    """Stands in for any card that summons a Scion of the Storm (a random summon makes a new one)."""
    last_breath = True

    def handle(self, stack, reason, *args, **kwargs):
        new = character_registry[SCION].new(player=self.manager.player, position=self.manager.position,
                                            golden=self.kwargs['golden'])
        self.manager.player.summon(self.manager.position, [new])


def arrives(route, golden, board_scions=(), spells_cast=None, own=(9, 7)):
    """(attack, health) of a Scion that arrives in slot 1 when the character there dies to the first hit back.
    `own`: the arriving Scion's own stats above its card's (a Croc's, learned from a fight it came out of)."""
    base = 4 if golden else 2
    if route == 'croc':
        inside = make_character(id=SCION, attack=base + own[0], health=base + own[1], golden=golden,
                                tribes=['mage'], own_stats=True)
        first = make_character(id=CROC, attack=10, health=10, tribes=['evil', 'animal'], position=1,
                               swallowed=[inside])
    else:
        first = make_character(id=FILLER, attack=1, health=1, position=1)
    player = make_player(characters=[first, *board_scions], treasures=[BOOTS], spells_cast=spells_cast)
    if route == 'summon':
        player.characters[1].register(SummonANewScion, golden=golden)
    wall = make_player(characters=[make_character(attack=10 ** 6, health=10 ** 6)])
    fight(player, wall, limit=1)
    arrived = player.characters[1]
    assert arrived.id == SCION
    return arrived.attack, arrived.health


ROUTES = ['croc', 'summon']


def own_stats(route, golden):
    base = 4 if golden else 2
    return (base + 9, base + 7) if route == 'croc' else (base, base)


@pytest.mark.parametrize('route', ROUTES)
@pytest.mark.parametrize('golden', [False, True])
@pytest.mark.parametrize('board_reads', [
    +1,  # the board's Scion gained Health of its own: it reads one spell too many (the Sphinx game, fight 13)
    0,
    -1,  # the board's Scion shows less than its card would (hypothesis: no log yet): it reads one too few
])
def test_a_scion_arriving_mid_fight_gets_the_spells_cast_given_whatever_the_board_shows(route, golden, board_reads):
    per_spell = 4 if golden else 2
    count = 20
    on_board = scion(count + board_reads, golden)
    attack, health = arrives(route, golden, [on_board], spells_cast=count)
    own_attack, own_health = own_stats(route, golden)
    assert (attack, health) == (own_attack + per_spell * count, own_health + per_spell * count)


@pytest.mark.parametrize('route', ROUTES)
@pytest.mark.parametrize('golden', [False, True])
def test_without_a_count_the_lowest_the_boards_scions_allow_is_used(route, golden):
    # One Scion with stats of its own (Aon's Attack, +3 Health per spell's worth), one with none: the second bounds
    # the count exactly.
    per_spell = 4 if golden else 2
    count = 12
    board_scions = [scion(count, golden, own_attack=40, own_health=3 * per_spell, position=6),
                    scion(count, golden, position=7)]
    own_attack, own_health = own_stats(route, golden)
    assert arrives(route, golden, board_scions) == (own_attack + per_spell * count, own_health + per_spell * count)


@pytest.mark.parametrize('route', ROUTES)
def test_without_a_count_or_a_scion_on_the_board_no_spells_are_counted(route):
    assert arrives(route, True) == own_stats(route, True)


def test_the_scion_out_of_a_croc_in_the_sphinx_game():
    # 2026-12-10 Sphinx game, round 14: a golden Scion that had come out of a Croc as 13/11 the fight before came out
    # again 13/11 and was 249/247 (59 spells, the log's CastSpell lines). The board's golden Scion, 278/245 (its own:
    # Aon's Attack and +5 Health), reads 60.
    on_board = make_character(id=SCION, attack=278, health=245, golden=True, tribes=['mage'], position=7)
    assert arrives('croc', True, [on_board], spells_cast=59, own=(9, 7)) == (249, 247)
