"""
"Give all your <tribe> everywhere ... permanently" (The Chupacabra's Slay for Monsters, Puff Puff's and Baby Puff
Puff's Last Breath for Puff Puffs) is a bonus the game keeps on the player (Player.everywhere_stats). It stays when
the card that gave it is gone, and every new card of the tribe the player gets later comes with it: a Mirror Mirror
copy, a token, a random summon.

- It is hidden: the log never says how big it is, and the board can't tell it from what else the characters gained
  (spells, supports, their own slays). So it is an input (`everywhere`, by tribe), none by default; the tracker learns
  it from a fight where a new card came out bigger than its card (sbbtracker/fight_replay.py).
- The effects grow it mid-fight, for the cards that come later in the same fight and after it (Player.everywhere).
- It is a new card's own stats, not a gain: Echowood doesn't share it.
- Real fight: Player.log 2026-12-10 round 17, whose Mirror Mirror copies of Monsters came out 1/1 and then +6 Attack.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

MIRROR = 'SBB_TREASURE_MIRRORUNIVERSE'
BEANS = 'SBB_SPELL_HERMESMAGICBEANS'  # (so the enemy attacks first)
CHUPACABRA = 'SBB_CHARACTER_THECHUPACABRA'
PUFF_PUFF = 'SBB_CHARACTER_PUFFPUFF'
BABY_PUFF_PUFF = 'SBB_CHARACTER_PUFFYPUFF'
NIAN = 'SBB_CHARACTER_NIAN,THESEATERROR'  # a 10/10 Evil Monster that does nothing
SHADOW_ASSASSIN = 'SBB_CHARACTER_SHADOWASSASSIN'  # a 2/4 Evil Monster
MEDUSA = 'SBB_CHARACTER_MEDUSA'  # a 3/3 Evil Monster (acts only when she attacks)
BOOM_HILDA = 'SBB_CHARACTER_GRUMBLEGORE'  # Support: +10 Attack
ECHOWOOD = 'SBB_CHARACTER_ECHOWOODSHAMBLER'
SHEEP = 'SBB_CHARACTER_SHEEP'  # a 1/1 Good Animal

MONSTERS_6 = {'monster': [6, 0]}  # six Chupacabra slays
PUFFS_4 = {'puff': [4, 4]}  # four Puff Puff Last Breaths


def char(id, position, attack, health, golden=False):
    cls = character_registry[id]
    return make_character(id=id, position=position, attack=attack, health=health, golden=golden,
                          tribes=[tribe.value for tribe in cls._tribes])


def fight_and_watch_summons(player, enemy, limit):
    """Fights, and returns each character the player summoned, as (id, slot, attack, health) when it arrived."""
    summons = []

    def observer(kind, character=None, **details):
        if kind == 'summon' and character.player is player:
            summons.append((character.id, character.position, character.attack, character.health))

    fight(player, enemy, limit=limit, observer=observer)
    return summons


def mirror_copy_of_slot_1(characters, everywhere=None, **kwargs):
    """The Mirror Mirror copy of the player's character in slot 1 (its only front-row one), which the enemy kills
    with the first attack of the fight: (attack, health) as it arrived."""
    player = make_player(characters=characters, treasures=[MIRROR], everywhere=everywhere, **kwargs)
    enemy = make_player(characters=[make_character(position=1, attack=1000, health=1000)], spells=[BEANS])
    (id, position, attack, health), *_ = fight_and_watch_summons(player, enemy, limit=1)
    assert (id, position) == (characters[0]['id'], 1)
    return attack, health


@pytest.mark.parametrize('victim, everywhere, expected', [
    (char(MEDUSA, 1, 9, 3), MONSTERS_6, (7, 1)),
    (char(NIAN, 1, 26, 20, golden=True), MONSTERS_6, (7, 1)),  # (the copy is a plain 1/1)
    (char(SHEEP, 1, 1, 1), MONSTERS_6, (1, 1)),  # (not a Monster)
    (char(NIAN, 1, 26, 20), PUFFS_4, (1, 1)),  # (another tribe's bonus)
    (char(BABY_PUFF_PUFF, 1, 5, 5), PUFFS_4, (1 + 4, 1 + 4)),  # (dies at once: its own Last Breath comes after)
], ids=('monster', 'golden_monster', 'not_a_monster', 'other_tribe', 'puff_puff'))
def test_a_new_card_comes_with_its_players_everywhere_bonus(victim, everywhere, expected):
    assert mirror_copy_of_slot_1([victim], everywhere) == expected


@pytest.mark.parametrize('board', [
    [char(MEDUSA, 1, 9, 3), char(NIAN, 5, 16, 10), char(SHADOW_ASSASSIN, 6, 8, 4)],  # all +6 Attack
    [char(NIAN, 1, 30, 10), char(MEDUSA, 5, 23, 3)],  # +20 Attack each: a Shadow Assassin's slays, a spell...
], ids=('six_each', 'twenty_each'))
def test_without_the_input_a_new_card_has_no_bonus_whatever_the_board_shows(board):
    # What the board's Monsters gained can't be told apart from the bonus: none is assumed (the safe default)
    assert mirror_copy_of_slot_1(board) == (1, 1)


def test_the_board_lends_a_new_card_its_support_on_top_of_the_bonus():
    # Boom Hilda in slot 5 supports slot 1 with +10 Attack: the copy came out 17/1 (Player.log 2026-12-10 round 16)
    board = [char(MEDUSA, 1, 19, 3), char(BOOM_HILDA, 5, 16, 5)]
    assert mirror_copy_of_slot_1(board, MONSTERS_6) == (1 + 6 + 10, 1)


@pytest.mark.parametrize('golden', (False, True))
def test_echowood_shares_a_new_cards_support_but_not_its_bonus(golden):
    # The game's golden Echowood gained 2 x 10 when Medusa's copy arrived with +6 and Boom Hilda's +10: the bonus is
    # the copy's own stats, the support a gain (Player.log 2026-12-10 round 16, line 154942)
    board = [char(MEDUSA, 1, 19, 3), char(BOOM_HILDA, 5, 16, 5), char(ECHOWOOD, 6, 2, 2, golden=golden)]
    player = make_player(characters=board, treasures=[MIRROR], everywhere=MONSTERS_6)
    enemy = make_player(characters=[make_character(position=1, attack=1000, health=1000)], spells=[BEANS])
    fight(player, enemy, limit=1)
    assert player.characters[6].attack == 2 + 10 * (2 if golden else 1)


@pytest.mark.parametrize('card', (MEDUSA, NIAN, SHADOW_ASSASSIN, BOOM_HILDA, CHUPACABRA, PUFF_PUFF, BABY_PUFF_PUFF,
                                  SHEEP))
@pytest.mark.parametrize('golden', (False, True))
def test_every_new_card_of_a_tribe_gets_that_tribes_bonus_once(card, golden):
    # a token, a random summon (Pumpkin King, Trojan Donkey): any card the player gets new. A golden one gets the bonus
    # once, as the effect gives it to a golden card on the board (hypothesis)
    player = make_player(everywhere={'monster': [6, 0], 'puff': [4, 4]})
    cls = character_registry[card]
    new = cls.new(player=player, position=2, golden=golden)

    tribes = {tribe.value for tribe in cls._tribes}
    bonus = (6, 0) if 'monster' in tribes else (4, 4) if 'puff' in tribes else (0, 0)
    multiplier = 2 if golden else 1
    assert (new.attack, new.health) == (cls._attack * multiplier + bonus[0], cls._health * multiplier + bonus[1])


@pytest.mark.parametrize('card, treasures, tribes_there', [
    (SHEEP, ['SBB_TREASURE_RADIANTPRISM'], {'monster', 'puff'}),  # (The World Tree: all types)
    (MEDUSA, ['SBB_TREASURE_RADIANTPRISM'], {'monster', 'puff'}),
    ('SBB_CHARACTER_JULIET', ['SBB_TREASURE_CURSEDTHRONE'], {'monster'}),  # (Cursed Throne: Royals are Monsters)
    (SHEEP, ['SBB_TREASURE_CURSEDTHRONE'], set()),
])
def test_the_tribes_that_count_are_those_the_card_has_on_its_side(card, treasures, tribes_there):
    # 2026-12-22 rounds 17 and 18: beside The World Tree, Mirror Mirror's copies of a Baby Bear, a Good Boy and a
    # Doombreath came with the Puff Puffs' bonus. The bonus is the only difference.
    def arrived(everywhere):
        player = make_player(treasures=treasures, everywhere=everywhere)
        new = character_registry[card].new(player=player, position=2, golden=False)
        player.summon(2, [new])
        return new.attack, new.health

    attack, health = arrived({})
    bonus_attack = 6 * ('monster' in tribes_there) + 4 * ('puff' in tribes_there)
    assert arrived({'monster': [6, 0], 'puff': [4, 4]}) == (attack + bonus_attack,
                                                           health + 4 * ('puff' in tribes_there))


def test_a_character_already_on_the_board_is_not_given_the_bonus_again():
    # its stats are what the log showed: whatever the bonus gave it is in them
    player = make_player(characters=[char(MEDUSA, 1, 9, 3)], everywhere=MONSTERS_6)
    assert (player.characters[1].attack, player.characters[1].health) == (9, 3)


@pytest.mark.parametrize('golden', (False, True))
def test_the_chupacabras_slays_grow_the_bonus_for_the_monsters_that_come_later(golden):
    # The Chupacabra (the only front-row character) slays a 0/1, then a ranged enemy kills it; its Mirror Mirror copy
    # is a new Monster. The bonus it grew stays with the player after the fight.
    player = make_player(characters=[char(CHUPACABRA, 1, 8, 1, golden=golden)], treasures=[MIRROR], spells=[BEANS],
                         everywhere={'monster': [3, 0]})
    enemy = make_player(characters=[make_character(position=1, attack=0, health=1),
                                    char(SHADOW_ASSASSIN, 5, 1000, 1000)])
    summons = fight_and_watch_summons(player, enemy, limit=2)

    step = 2 if golden else 1
    assert summons == [(CHUPACABRA, 1, 1 + 3 + step, 1)]
    assert player.everywhere == {Tribe.MONSTER: (3 + step, 0)}


@pytest.mark.parametrize('dying', (PUFF_PUFF, BABY_PUFF_PUFF))
@pytest.mark.parametrize('golden', (False, True))
def test_a_puff_puffs_last_breath_grows_every_puff_puffs_bonus(dying, golden):
    # "All your Puff Puffs" is the tribe: Puff Puff's and Baby Puff Puff's Last Breaths grow the same bonus, and give
    # both kinds on the board +1/+1 (golden +2/+2) (card text; no fight with both has been seen)
    board = [char(dying, 1, 10, 10, golden=golden), char(PUFF_PUFF, 5, 9, 9), char(BABY_PUFF_PUFF, 6, 3, 3)]
    player = make_player(characters=board, everywhere=PUFFS_4)
    enemy = make_player(characters=[make_character(position=1, attack=1000, health=1000)], spells=[BEANS])
    fight(player, enemy, limit=1)

    step = 2 if golden else 1
    assert [(c.attack, c.health) for c in player.valid_characters()] == [(9 + step, 9 + step), (3 + step, 3 + step)]
    assert player.everywhere == {Tribe.PUFF_PUFF: (4 + step, 4 + step)}


@pytest.mark.parametrize('r', range(10))
def test_real_fight_mirror_mirror_copies_of_monsters_after_the_chupacabra_was_sold(r):
    """Player.log 2026-12-10 round 17. The opponent had no Chupacabra any more; six slays of one had given their
    Monsters +6 Attack (an input: the tracker learned it in round 16). Each Mirror Mirror copy came out 1/1 and then
    +6 Attack (+10 more in slots 1-2, which Boom Hilda supports): Nian 7/1, Medusa 17/1, Monster Book 7/1. (The enemy
    here kills a random one.)"""
    characters = [
        char(MEDUSA, 1, 21, 5),
        char(MEDUSA, 2, 21, 5),
        char('SBB_CHARACTER_MONSTERBOOK', 3, 22, 8, golden=True),
        char(NIAN, 4, 34, 22, golden=True),
        char(BOOM_HILDA, 5, 18, 7),
        char(SHADOW_ASSASSIN, 6, 30, 11, golden=True),
        char('SBB_CHARACTER_MONSTERLORD', 7, 46, 28, golden=True),
    ]
    player = make_player(characters=characters, hero='SBB_HERO_MUERTE', everywhere=MONSTERS_6,
                         treasures=['SBB_TREASURE_CLOAKOFTHEASSASSIN', MIRROR])
    enemy = make_player(characters=[make_character(position=1, attack=1000, health=1000)], spells=[BEANS])
    summons = fight_and_watch_summons(player, enemy, limit=1)

    (id, position, attack, health), = summons
    assert (attack, health) == {1: (17, 1), 2: (17, 1), 3: (7, 1), 4: (7, 1)}[position]
