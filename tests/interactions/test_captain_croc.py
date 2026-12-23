"""
Captain Croc: "Last Breath: Summon the character I swallowed" (golden: "all the characters I've swallowed"). Croc Bait
swallows a character of its player's board and turns it into a 10/10 Croc. What a Croc holds isn't on the board, so it
comes in the input as `swallowed`, with its own stats; the tracker follows it from the cast (see
CaptainCrocLastBreath and TO-035).
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.exceptions import SBBBSCrocException
from sbbbattlesim.simulate import own_stats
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


# -- what comes out has its own stats; what a board lends stays with the board (TO-035) -------------------------
# A swallowed character comes out with the stats it has by itself, and the fight's board lends it what it lends then.
# What the board it was swallowed from lent it is in the stats the shop showed: own_stats takes that off, by that
# board (the fight's board may be another: a treasure found since, a supporter gone).

SCION = 'SBB_CHARACTER_THEGREATANDPOWERFUL'
CRAFTY = 'SBB_CHARACTER_DWARVENARTIFICER'
BOOM_HILDA = 'SBB_CHARACTER_GRUMBLEGORE'
GODMOTHER = 'SBB_CHARACTER_FAIRYGODMOTHER'
CREEPER = 'SBB_CHARACTER_DARKWOODCREEPER'
SIREN = 'SBB_CHARACTER_LOBO'
CROWN = 'SBB_TREASURE_CROWNOFATLAS'
WAND = 'SBB_TREASURE_FAIRYQUEENSWAND'
SPEAR = 'SBB_TREASURE_SPEAROFACHILLES'
REDUPLICATOR = 'SBB_TREASURE_REDUPLICATOR'
OTHER_TREASURE = 'SBB_TREASURE_COMPACTMIRROR'


def cat(attack=3, health=3, **kwargs):
    return make_character(**{**dict(id=CAT, attack=attack, health=health, tribes=['animal']), **kwargs})


def shop(*characters, hand=(), treasures=(), **kwargs):
    return dict(characters=list(characters), hand=list(hand), treasures=list(treasures), hero=None, spells=[],
                level=6, **kwargs)


def shown(char, position=1, **stats):
    return dict(char, position=position, **stats)


@pytest.mark.parametrize('board, own', [
    (shop(shown(cat())), (3, 3)),
    # auras: a treasure's (Fairy Queen's Wand: +7/+7), a character's (Fairy Godmother: +2/+2 to other Good ones)
    (shop(shown(cat(10, 10)), treasures=[WAND]), (3, 3)),
    (shop(shown(cat(5, 5, tribes=['animal', 'good'])), make_character(id=GODMOTHER, position=7)), (3, 3)),
    # a Support, from behind it (Boom Hilda: +10 Attack, golden +20), and not from elsewhere
    (shop(shown(cat(13, 3)), make_character(id=BOOM_HILDA, position=5)), (3, 3)),
    (shop(shown(cat(23, 3)), make_character(id=BOOM_HILDA, position=5, golden=True)), (3, 3)),
    (shop(shown(cat()), make_character(id=BOOM_HILDA, position=7)), (3, 3)),
    # its own aura: +2/+2 for each spell cast by then (Scion of the Storm), for each treasure (Crafty)
    (shop(shown(cat(8, 8, id=SCION, tribes=['mage'])), spells_cast=3), (2, 2)),
    (shop(shown(cat(6, 6, id=CRAFTY, tribes=['dwarf'])), treasures=[BOOTS, OTHER_TREASURE]), (2, 2)),
    # all at once
    (shop(shown(cat(20, 10)), make_character(id=BOOM_HILDA, position=5), treasures=[WAND]), (3, 3)),
])
def test_own_stats_are_what_the_shop_showed_less_what_that_board_lent(board, own):
    result = own_stats(board, 'characters', 0)
    assert (result['attack'], result['health']) == own


def test_own_stats_of_a_card_in_the_hand():
    # (an aura reaches the hand in the shop, a Support doesn't)
    board = shop(make_character(id=BOOM_HILDA, position=5), hand=[cat(1, 1), cat(10, 10)], treasures=[WAND])
    result = own_stats(board, 'hand', 1)
    assert (result['attack'], result['health']) == (3, 3)


def test_own_stats_do_not_ask_what_a_croc_on_that_board_holds():
    board = shop(shown(cat()), dict(croc(None, position=2)))
    del board['characters'][1]['swallowed']
    assert own_stats(board, 'characters', 0)['attack'] == 3


def test_a_tribe_the_board_lent_is_not_its_own():
    # Crown of Atlas: "Your Animals have +1/+1 and are Good". A Cat is an Evil Animal.
    board = shop(shown(cat(4, 4, tribes=['animal', 'good'])), treasures=[CROWN])
    assert own_stats(board, 'characters', 0) == {'attack': 3, 'health': 3, 'tribes': ['animal', 'evil']}


def comes_out(contents, treasures=(), spells_cast=None):
    player = make_player(characters=[croc(contents)], treasures=[BOOTS, *treasures],
                         spells_cast=spells_cast)
    fight(player, wall(), limit=1)
    arrived = board(player)[1]
    return arrived.attack, arrived.health


@pytest.mark.parametrize('card, treasures, spells_cast, expected', [
    (cat(), [], None, (3, 3)),
    (cat(), [CROWN], None, (4, 4)),
    # The Wand came after the swallow (three Crocs combined give a treasure): what comes out has all of its +7/+7
    # (played fight, 2026-12-23 round 16: an Aon came out 62/15 and became 69/22).
    (cat(), [WAND], None, (10, 10)),
    (cat(2, 2, id=SCION, tribes=['mage']), [], 5, (12, 12)),
    (cat(2, 2, id=CRAFTY, tribes=['dwarf']), [OTHER_TREASURE], None, (6, 6)),
])
def test_the_fights_board_lends_what_comes_out_all_that_it_lends(card, treasures, spells_cast, expected):
    assert comes_out([card], treasures, spells_cast) == expected


def test_the_opponents_eye_of_ares_is_lent_to_what_comes_out():
    player = side(croc([cat()]))
    enemy = make_player(characters=[make_character(attack=1000, health=100000)], treasures=['SBB_TREASURE_EYESOFARES'])
    fight(player, enemy, limit=1)
    assert (board(player)[1].attack, board(player)[1].health) == (8, 3)


def test_an_aura_whose_giver_died_first_is_not_lent_to_what_comes_out():
    # Fairy Godmother: "Your other Good characters have +2/+2". She dies first.
    godmother = make_character(id=GODMOTHER, attack=1, health=1, tribes=['good'], position=1)
    player = side(godmother, croc([cat(tribes=['animal', 'good'])], position=2))
    fight(player, wall(), limit=2)  # (she attacks and dies; the wall's attack kills the Croc)
    assert (board(player)[2].id, board(player)[2].attack, board(player)[2].health) == (CAT, 3, 3)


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


def test_a_croc_inside_a_croc_gives_back_what_it_holds():
    # Croc Bait cast twice (Wand of Weirding: "When you buy a spell, cast it twice") swallows the character, then the
    # Croc it made: a Croc holding a Croc (record 2026-12-06 23:22, round 16).
    player = side(croc([croc([cat()])]), treasures=[CROWN])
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
    contents = [make_character(id=card, attack=1, health=1, golden=golden)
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


# -- a copy of a Croc -------------------------------------------------------------------------------------------
# It holds what the Croc holds: not another card like it, but the same card, so what comes out of the copy has the
# stats that card keeps, as they are by then (SwallowedCard; played fight, 2026-12-23 round 16).

def summons(player, enemy, card_id):
    """Fights to the end. {side: [(attack, health) on arrival of each `card_id` summoned]}, and for each one on the
    enemy's side, the (attack, health) of the first `card_id` on the player's side then."""
    arrived, original = {player: [], enemy: []}, []

    def observer(kind, character=None, **kwargs):
        if kind == 'summon' and character.id == card_id:
            arrived[character.player].append((character.attack, character.health))
            if character.player is enemy:
                original.append(next((char.attack, char._base_health) for char in board(player).values()
                                     if char.id == card_id))
    fight(player, enemy, observer=observer)
    return arrived, original


def siren(golden=False):
    """The enemy: she kills the Croc and copies it; what comes out of the Croc then wins the fight."""
    return make_player(characters=[make_character(id=SIREN, attack=1000, health=2000, golden=golden)],
                       treasures=[BOOTS])


@pytest.mark.parametrize('golden_siren, copies', [(False, 1), (True, 2)])
@pytest.mark.parametrize('golden_croc, held', [(False, 1), (True, 2)])
def test_southern_sirens_copy_of_a_croc_holds_what_the_croc_held(golden_siren, copies, golden_croc, held):
    contents = [cat(100, 100000 + n) for n in range(held)]
    player, enemy = make_player(characters=[croc(contents, golden=golden_croc)]), siren(golden_siren)
    arrived, _ = summons(player, enemy, CAT)
    assert arrived[player] == [(100, 100000 + n) for n in range(held)]
    assert sorted(arrived[enemy]) == sorted(arrived[player] * copies)


def test_a_copy_on_the_same_board_holds_what_the_croc_holds():
    # Reduplicator: "The first time you summon a character each brawl, summon another copy of it" (hypothesis for a
    # Croc: no log has one). The Croc summoned is one that was inside another.
    player = side(croc([croc([cat(7, 1)])]), treasures=[REDUPLICATOR])
    enemy = wall()
    arrived, _ = summons(player, enemy, CAT)
    assert arrived[player] == [(7, 1)] * 2


def test_a_this_brawl_bonus_comes_out_of_the_croc_and_not_of_its_copies():
    # Blaze of Glory: "+10 Attack this brawl", given before the swallow.
    player = make_player(characters=[croc([cat(110, 100000, this_brawl=[10, 0])])])
    enemy = siren(golden=True)
    arrived, _ = summons(player, enemy, CAT)
    assert arrived == {player: [(110, 100000)], enemy: [(100, 100000)] * 2}


def test_what_the_character_gains_permanently_comes_out_of_the_copies_too():
    # Darkwood Creeper: "When one of your characters survives damage, give it +1 Attack permanently". A copy opened
    # later gives the Creeper as it is by then.
    creeper = cat(110, 100000, id=CREEPER, tribes=['evil', 'treant'], this_brawl=[10, 0])
    player, enemy = make_player(characters=[croc([creeper])]), siren(golden=True)
    arrived, original = summons(player, enemy, CREEPER)
    assert len(arrived[enemy]) == 2
    assert arrived[enemy] == [(attack - 10, health) for attack, health in original]
    assert max(attack for attack, _ in arrived[enemy]) > 100


def test_what_the_character_gains_for_the_brawl_does_not():
    # Spear of Achilles: "When one of your characters attacks, give it +7/+7 this brawl."
    player = make_player(characters=[croc([cat(100, 100000)])], treasures=[SPEAR])
    enemy = siren(golden=True)
    arrived, original = summons(player, enemy, CAT)
    assert arrived[enemy] == [(100, 100000)] * 2
    assert max(attack for attack, _ in original) > 100
