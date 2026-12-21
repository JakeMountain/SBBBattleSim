"""
Captain Croc: "Last Breath: Summon the character I swallowed" (golden: "all the characters I've swallowed"). Croc Bait
swallows a character of its player's board and turns it into a 10/10 Croc. What a Croc holds isn't on the board, so it
comes in the input as `swallowed`; the tracker follows it from the cast (see CaptainCrocLastBreath and TO-035).
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.exceptions import SBBBSCrocException
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

CROC = 'SBB_CHARACTER_CAPTAINCROC'
BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''
WITCH = 'SBB_CHARACTER_WICKEDWITCHOFTHEWEST'
CAT = 'SBB_CHARACTER_CAT'
FILLER = 'SBB_CHARACTER_BABYROOT'


def swallowed(id=WITCH, attack=208, health=52, golden=True, tribes=('evil', 'mage')):
    return make_character(id=id, attack=attack, health=health, golden=golden, tribes=list(tribes), cost=3)


def croc(contents, golden=False, position=1, **kwargs):
    stats = 20 if golden else 10
    return make_character(id=CROC, attack=stats, health=stats, golden=golden, tribes=['evil', 'animal'],
                          position=position, swallowed=contents, **kwargs)


def side(*characters, treasures=()):
    """A side whose first character (the Croc, in these tests) attacks first."""
    return make_player(characters=list(characters), treasures=[BOOTS, *treasures])


def wall():
    """What the Croc attacks: it dies to the hit back."""
    return make_player(characters=[make_character(attack=1000, health=100000)])


def board(player):
    return {slot: char for slot, char in player.characters.items() if char is not None}


def test_a_croc_summons_what_it_swallowed_into_its_slot_with_its_stats():
    # The played fight (2026-12-09, round 17): a Croc holding a golden 208/52 Wicked Witch of the East (the card's
    # id says WEST) died, and the Witch came out 208/52 in the Croc's slot.
    player = side(croc([swallowed()], position=4))
    fight(player, wall(), limit=1)

    arrived = board(player)[4]
    assert (arrived.id, arrived.attack, arrived.health, arrived.golden) == (WITCH, 208, 52, True)


@pytest.mark.parametrize('golden, expected', [
    # A golden Croc (three combined) summons all it holds, the first into its own slot and the rest in the spawn
    # order from there (TO-021: from slot 2, 2 3 4 1 ...).
    (True, {2: 'first', 3: 'second', 4: 'third'}),
    # A Croc summons only "the character I swallowed": it holds one.
    (False, {2: 'first'}),
])
def test_a_golden_croc_summons_everything_it_swallowed_in_order(golden, expected):
    contents = [swallowed(id=CAT, attack=n, health=n, golden=False, tribes=['animal']) for n in (1, 2, 3)]
    player = side(croc(contents, golden=golden, position=2))
    fight(player, wall(), limit=1)

    names = {1: 'first', 2: 'second', 3: 'third'}
    assert {slot: names[char.attack] for slot, char in board(player).items()} == expected


# -- what comes out keeps its own stats; auras are worked out again (TO-035) ------------------------------------
# A swallowed character is given with the stats its board showed when it was swallowed. What the board's auras and
# its own aura gave it then is not its own: it is lent again when it comes out, so it isn't counted twice, and an
# aura that grew meanwhile (spells cast since) comes out grown.

SCION = 'SBB_CHARACTER_THEGREATANDPOWERFUL'
CRAFTY = 'SBB_CHARACTER_DWARVENARTIFICER'
CROWN = 'SBB_TREASURE_CROWNOFATLAS'
OTHER_TREASURE = 'SBB_TREASURE_COMPACTMIRROR'


def comes_out(contents, treasures=(), spells_cast=None):
    player = make_player(characters=[croc(contents)], treasures=[BOOTS, *treasures],
                         spells_cast=spells_cast)
    fight(player, wall(), limit=1)
    arrived = board(player)[1]
    return arrived.attack, arrived.health


def test_the_sides_auras_are_lent_again_not_kept_twice():
    # Crown of Atlas: "Your Animals have +1/+1 and are Good". The Cat showed 4/4 with it when it was swallowed.
    cat = swallowed(id=CAT, attack=4, health=4, golden=False, tribes=['animal', 'good'])
    assert comes_out([cat], treasures=[CROWN]) == (4, 4)


def test_the_opponents_eye_of_ares_was_not_in_what_it_was_swallowed_with():
    # Swallowed in the shop, where the opponent's treasures lend nothing: the Cat comes out with its 3 and the Eye's 5.
    player = side(croc([swallowed(id=CAT, attack=3, health=3, golden=False, tribes=['animal'])]))
    enemy = make_player(characters=[make_character(attack=1000, health=100000)], treasures=['SBB_TREASURE_EYESOFARES'])
    fight(player, enemy, limit=1)
    assert (board(player)[1].attack, board(player)[1].health) == (8, 3)


def test_an_aura_whose_giver_died_first_is_not_lent_to_what_comes_out():
    # Fairy Godmother: "Your other Good characters have +2/+2". The Cat showed 5/5 with her; she dies first, so it
    # comes out with its own 3/3.
    godmother = make_character(id='SBB_CHARACTER_FAIRYGODMOTHER', attack=1, health=1, tribes=['good'], position=1)
    cat = swallowed(id=CAT, attack=5, health=5, golden=False, tribes=['animal', 'good'])
    player = side(godmother, croc([cat], position=2))
    fight(player, wall(), limit=2)  # (she attacks and dies; the wall's attack kills the Croc)
    assert (board(player)[2].id, board(player)[2].attack, board(player)[2].health) == (CAT, 3, 3)


def test_a_scion_of_the_storm_comes_out_with_every_spell_cast_this_game():
    # +2/+2 for each spell: swallowed showing 8/8 after 3 spells (2/2 of its own), 5 spells cast by the fight.
    scion = swallowed(id=SCION, attack=8, health=8, golden=False, tribes=['mage'])
    scion['spells_cast'] = 3
    assert comes_out([scion], spells_cast=5) == (12, 12)


def test_crafty_comes_out_with_its_treasures_once():
    # +2/+2 for each treasure: two treasures, so it showed 6/6 (2/2 of its own).
    crafty = swallowed(id=CRAFTY, attack=6, health=6, golden=False, tribes=['dwarf'])
    assert comes_out([crafty], treasures=[OTHER_TREASURE]) == (6, 6)


def test_stats_learned_from_a_croc_that_came_out_are_already_its_own():
    # (a fight's log shows what comes out with its own stats; the auras follow as updates)
    cat = dict(swallowed(id=CAT, attack=3, health=3, golden=False, tribes=['animal']), own_stats=True)
    assert comes_out([cat], treasures=[CROWN]) == (4, 4)


@pytest.mark.parametrize('card_id, stats, treasures, spells_cast, own', [
    (SCION, 12, (), 5, 2),
    (CRAFTY, 6, (OTHER_TREASURE,), None, 2),
])
def test_a_cards_own_aura_is_not_part_of_its_own_stats(card_id, stats, treasures, spells_cast, own):
    # What a copy, a transform or a summon of an existing character takes along (Southern Siren's copy) doesn't
    # include it: the copy's own OnSummon / OnSpawn gives it again.
    from sbbbattlesim.characters import registry
    player = make_player(treasures=[BOOTS, *treasures], spells_cast=spells_cast)
    char = registry[card_id](player=player, **make_character(id=card_id, attack=stats, health=stats))
    assert char.own_stats()[:2] == (own, own)


def test_a_croc_inside_a_croc_gives_back_what_it_holds_with_auras_counted_once():
    # Croc Bait cast twice (Wand of Weirding: "When you buy a spell, cast it twice") swallows the character, then the
    # Croc it made: a Croc holding a Croc (record 2026-12-06 23:22, round 16). The Cat showed 4/4 with Crown of Atlas
    # when it was swallowed. The inner Croc arrives after setup, so the outer one works out what that one holds too:
    # the Cat comes out 4/4, not 5/5.
    cat = swallowed(id=CAT, attack=4, health=4, golden=False, tribes=['animal', 'good'])
    player = side(croc([croc([cat])]), treasures=[CROWN])
    fight(player, wall(), limit=2)  # (the Croc dies attacking; the wall hits the inner Croc)
    assert (board(player)[1].id, board(player)[1].attack, board(player)[1].health) == (CAT, 4, 4)


MONSTER_BOOK = 'SBB_CHARACTER_MONSTERBOOK'
GREAT_PUMPKIN = 'SBB_CHARACTER_PUMPKINKING'


@pytest.mark.parametrize('croc_slot, taken, expected', [
    # Two golden Crocs in a played fight (record 2026-12-06 23:22, round 16), each made of three Crocs: it holds what
    # they held, in the order the triple named them. One in slot 7 held a Scion of the Storm, a golden Monster Book
    # and a golden Great Pumpkin; slots 5 and 6 were taken; they came out in 7, 4 and 3 (TO-021, from 7: 7 6 5 4 3).
    (7, (5, 6), {7: SCION, 4: MONSTER_BOOK, 3: GREAT_PUMPKIN}),
    # The other, in slot 6 with slot 7 taken, held two (Crocs, each holding one): they came out in 6 and 5. A third
    # would go to 3 (from 6: 6 7 5 3).
    (6, (7,), {6: SCION, 5: MONSTER_BOOK, 3: GREAT_PUMPKIN}),
])
def test_a_golden_croc_summons_in_the_order_swallowed_from_its_slot(croc_slot, taken, expected):
    contents = [dict(make_character(id=card, attack=1, health=1, golden=golden), own_stats=True)
                for card, golden in ((SCION, False), (MONSTER_BOOK, True), (GREAT_PUMPKIN, True))]
    fillers = [make_character(id=FILLER, attack=0, health=100, position=slot) for slot in taken]  # (they don't attack)
    player = side(croc(contents, golden=True, position=croc_slot), *fillers)
    fight(player, wall(), limit=1)

    assert {slot: char.id for slot, char in board(player).items() if char.id != FILLER} == expected


def test_a_golden_croc_on_a_full_board_summons_only_what_fits():
    # The Croc's own slot is free once it is gone, so the first one always comes out; the rest need room.
    contents = [swallowed(id=CAT, attack=n, health=n, golden=False, tribes=['animal']) for n in (1, 2, 3)]
    player = side(croc(contents, golden=True, position=1),
                  *[make_character(id=FILLER, attack=0, health=100, position=slot) for slot in range(2, 8)])
    fight(player, wall(), limit=1)

    assert (board(player)[1].id, board(player)[1].attack) == (CAT, 1)
    assert [char.id for char in board(player).values()].count(CAT) == 1


def test_a_croc_that_swallowed_nothing_summons_nothing():
    player = side(croc([], position=1))
    fight(player, wall(), limit=1)
    assert board(player) == {}


def test_a_croc_whose_contents_are_unknown_cannot_be_simulated():
    with pytest.raises(SBBBSCrocException):
        make_player(characters=[croc(None)])


def test_a_croc_made_by_a_card_rather_than_croc_bait_holds_nothing():
    from sbbbattlesim.characters import registry
    player = make_player()
    new = registry[CROC].new(player=player, position=1, golden=False)
    assert new.swallowed == []


def test_a_copy_of_a_croc_holds_what_the_croc_holds():
    # (Reduplicator, and Phoenix Feather's extra copies with a Mimic. Hypothesis: no log has had one yet.)
    from sbbbattlesim.characters import registry
    player = make_player()
    original = registry[CROC](player=player, **croc([swallowed()]))
    assert original.copy().swallowed == original.swallowed
