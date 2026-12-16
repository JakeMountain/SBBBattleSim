"""
The order of the Last Breaths of characters that die together (action.die_together, TO-040 in the tracker's
docs/combat-trigger-order.md), from 83 logged death steps with two or more Last Breaths:

a. the Last Breaths that summon come before those that don't, on both sides; Three Big Pigs' comes after the other
   summoning ones;
b. then the attacking side's before the other side's;
c. then, on one side, from the highest slot.
"""
import random

import pytest

from sbbbattlesim import fight
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''
FILLER = dict(attack=0, health=200)


class PreferRandom(random.Random):
    """Picks the first choice `prefer` accepts (any choice otherwise, seeded)."""

    def __init__(self, prefer):
        super().__init__(0)
        self.prefer = prefer

    def choice(self, seq):
        return next((x for x in seq if self.prefer(x)), None) or super().choice(seq)


def summons_in_order(player, enemy, **kwargs):
    """The players' summons in the order they appeared: [(player, card id)]."""
    events = []
    fight(player, enemy, limit=1, observer=lambda kind, **d: events.append((kind, d)), **kwargs)
    return [(d['character'].player, d['character'].id) for kind, d in events if kind == 'summon']


# (dead card, what its Last Breath summons)
SUMMONERS = [
    ('SBB_CHARACTER_BLACKCAT', 'SBB_CHARACTER_CAT'),
    ('SBB_CHARACTER_PAPABEAR', 'SBB_CHARACTER_MAMABEAR'),
    ('SBB_CHARACTER_PRINCESSPEEP', 'SBB_CHARACTER_SHEEP'),
    ('SBB_CHARACTER_BABYBEAR', 'SBB_CHARACTER_PAPABEAR'),
    ('SBB_CHARACTER_TWEEDLEDEE', 'SBB_CHARACTER_TWEEDLEDUM'),
    ('SBB_CHARACTER_THREEBIGPIGS', 'SBB_CHARACTER_PIGGY'),
]


@pytest.mark.parametrize('summoner, token', SUMMONERS)
def test_a_summoning_last_breath_on_the_attacked_side_plays_before_the_attackers_wretched_mummy(summoner, token):
    """The attacked side's summon takes the slots before the attacker's Mummy (whose Last Breath doesn't summon) kills
    anyone: the Mummy's victim's slot stays empty. (game.log 2026-12-14 fight 10: a Three Big Pigs attacked by a
    Mummy summoned two Pigs into the two free slots; then the Mummy killed a Riverwish Mermaid, and no third Pig.)"""
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_WRETCHEDMUMMY', position=1, attack=50, health=1)],
        treasures=[BOOTS],
    )
    enemy = make_player(
        characters=[make_character(id=summoner, position=1, attack=1, health=1)]
                   + [make_character(position=p, attack=0, health=1) for p in range(2, 7)],
    )
    # (the Mummy attacks the summoner, and its Last Breath hits the character at slot 2)
    events = []
    fight(player, enemy, limit=1, observer=lambda kind, **d: events.append((kind, d)), rng=PreferRandom(
        lambda x: getattr(x, 'id', None) == summoner or getattr(x, 'position', 0) == 2))

    summons = [i for i, (kind, d) in enumerate(events) if kind == 'summon']
    mummy_hits = [i for i, (kind, d) in enumerate(events) if kind == 'damage'
                  and d['source'].id == 'SBB_CHARACTER_WRETCHEDMUMMY' and d['target'].position == 2]
    assert summons and mummy_hits and max(summons) < mummy_hits[0]
    assert enemy.characters[1].id == token and enemy.characters[2] is None


@pytest.mark.parametrize('attacker_first', [True, False])
@pytest.mark.parametrize('summoner, token', SUMMONERS[:2])
def test_with_the_same_last_breath_on_both_sides_the_attacking_side_plays_first(summoner, token, attacker_first):
    """Two Black Cats (or Papa Bears) trade: the attacking one's summon comes first, whichever player that is.
    (Logs: Black Cat against Black Cat, Friendly Spirit against Friendly Spirit, Puff Puff against Puff Puff: the
    attacker's first in 9 of 10 steps; the one exception is open, TO-040.)"""
    player = make_player(characters=[make_character(id=summoner, position=1, attack=1, health=1)],
                         treasures=[BOOTS] if attacker_first else [])
    enemy = make_player(characters=[make_character(id=summoner, position=1, attack=1, health=1)],
                        treasures=[] if attacker_first else [BOOTS])
    attacking = player if attacker_first else enemy

    summons = summons_in_order(player, enemy)

    assert summons[0] == (attacking, token)


@pytest.mark.parametrize('pigs_attacked', [True, False])
@pytest.mark.parametrize('other, token', [s for s in SUMMONERS if s[0] != 'SBB_CHARACTER_THREEBIGPIGS'])
def test_three_big_pigs_last_breath_plays_after_the_other_summoning_ones(other, token, pigs_attacked):
    """A Doombreath kills a character and the one behind it: the other summoner's token takes its own slot, and the
    Pigs only the room left, wherever the two stood. (game.log 2026-12-14 fight 14: Papa Bear, attacked at slot 1, and
    a Three Big Pigs behind it at slot 5: Mama Bear, then one Pig; shared logs: Captain Croc, twice.)"""
    pigs, other_slot = (1, 5) if pigs_attacked else (5, 1)
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_DOOMBREATH', position=1, attack=50, health=500)],
        treasures=[BOOTS],
    )
    enemy = make_player(
        characters=[make_character(id='SBB_CHARACTER_THREEBIGPIGS', position=pigs, attack=1, health=1),
                    make_character(id=other, position=other_slot, attack=1, health=1, tribes=[Tribe.GOOD])]
                   + [make_character(position=p, **FILLER) for p in (2, 3, 4, 6, 7)],
    )
    summons = summons_in_order(player, enemy, rng=PreferRandom(lambda x: getattr(x, 'position', 0) == 1))

    assert summons[0] == (enemy, token)
    assert enemy.characters[other_slot].id == token


def test_on_one_side_the_highest_slot_plays_first():
    """Two of the same Last Breath on one side: the one in the higher slot first, attacked or not. (Shared logs: two
    Wombats in Disguise, the attacked one at slot 1 after the one at slot 5; two Friendly Spirits; two Black Cats.)
    Here two Black Cats, the attacked one in front: the back one's Cat comes first and takes the first free slot it
    looks for, its own."""
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_DOOMBREATH', position=1, attack=50, health=500)],
        treasures=[BOOTS],
    )
    enemy = make_player(
        characters=[make_character(id='SBB_CHARACTER_BLACKCAT', position=1, attack=1, health=1),
                    make_character(id='SBB_CHARACTER_BLACKCAT', position=5, attack=1, health=1)],
    )
    events = []
    fight(player, enemy, limit=1, observer=lambda kind, **d: events.append((kind, d)),
          rng=PreferRandom(lambda x: getattr(x, 'position', 0) == 1))

    positions = [d['character'].position for kind, d in events if kind == 'summon']
    assert positions == [5, 1]
