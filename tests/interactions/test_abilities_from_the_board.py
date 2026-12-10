"""
A character's ability only works from the board: not once it died, not once it was transformed, not while it waits in
the hand (commit 89f75c0, Event.board_only). The exception is what a character sets up for after it has gone: Romeo's
Last Breath waits for his Juliet.
"""
import random

import pytest

from sbbbattlesim import fight
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnSummon
from tests import make_character, make_player

PLAYER_ABILITIES = {
    # card: what sets it off. 'summon' = an Animal is summoned, 'spell' = a spell is cast, 'start' = the brawl starts
    'SBB_CHARACTER_PROSPERO': 'summon',  # Bearstine
    'SBB_CHARACTER_HUNGRYHUNGRYHIPPOCAMPUS': 'summon',
    'SBB_CHARACTER_SUMMONER': 'spell',  # Aon
    "SBB_CHARACTER_WIZARD'SFAMILIAR": 'spell',
    'SBB_CHARACTER_TIM': 'spell',  # Spell Weaver
    'SBB_CHARACTER_THEGREATANDPOWERFUL': 'spell',  # Scion of the Storm
    'SBB_CHARACTER_ROBINWOOD': 'start',
}


def stats(*characters):
    return [(char.attack, char.health) for char in characters]


def play(card_id, how):
    """
    One character with a player-level ability, then something that ability reacts to. Returns what the trigger changed:
    the stats of the characters around it (and of an Animal summoned), and of the card itself.
    """
    trigger = PLAYER_ABILITIES[card_id]
    hand = [make_character(id=card_id, position=0, attack=3, health=3)] if how == 'in hand' else []
    on_board = [] if how in ('in hand', 'absent') else [make_character(id=card_id, position=1, attack=3, health=3)]
    player = make_player(
        level=6,
        characters=on_board + [make_character(position=2, attack=5, health=5, tribes=['mage', 'animal'])],
        hand=hand,
    )
    enemy = make_player(characters=[make_character(position=1, attack=2, health=2)])
    player.rng = enemy.rng = random.Random(0)
    player.prepare_combat()
    enemy.prepare_combat()
    player.opponent, enemy.opponent = enemy, player
    card = (player.characters[1] if on_board else player.hand[0] if hand else None)
    if how == 'dead':
        card.dead = True
        player.despawn(card)
    elif how == 'transformed':
        player.transform(card, character_registry['SBB_CHARACTER_CAT'].new(player=player, position=1, golden=False))

    watched = [player.characters[2]] + [char for char in enemy.characters.values() if char is not None]
    before = stats(*watched, *([card] if card else []))
    sheep = character_registry['SBB_CHARACTER_SHEEP'].new(player=player, position=3, golden=False)
    if trigger == 'summon':
        player.summon(3, [sheep])
    elif trigger == 'spell':
        player.cast_spell('SBB_SPELL_HERMESMAGICBEANS')
    else:
        player('OnStart')
    after = stats(*watched, *([card] if card else []))
    summoned = stats(sheep) if trigger == 'summon' else []
    return [(a1 - b1, a2 - b2) for (a1, a2), (b1, b2) in zip(after, before)], summoned


@pytest.mark.parametrize('how', ('dead', 'transformed', 'in hand'))
@pytest.mark.parametrize('card_id', PLAYER_ABILITIES)
def test_a_character_off_the_board_has_no_player_level_ability(card_id, how):
    nothing = play(card_id, 'absent')
    on_board = play(card_id, 'on board')
    off_board = play(card_id, how)

    # (it affects nobody, and not itself: the same as if it had never been there. Its own change comes last.)
    assert off_board[0][:len(nothing[0])] == nothing[0]
    assert all(change == (0, 0) for change in off_board[0][len(nothing[0]):])
    assert off_board[1] == nothing[1]
    # (the card does something while it is on the board, so the comparison means something)
    assert on_board != nothing


def test_romeos_last_breath_still_brings_juliet_back_buffed():
    """What Romeo's Last Breath sets up outlives him: Juliet's buff waits for her after Romeo has died."""
    player = make_player(characters=[make_character(id='SBB_CHARACTER_ROMEO', position=1, attack=5, health=3)])
    enemy = make_player(characters=[make_character(position=1, attack=0, health=1)])
    player.opponent, enemy.opponent = enemy, player
    juliet = character_registry['SBB_CHARACTER_JULIET'].new(player=player, position=2, golden=False)
    juliet.dead = True
    player.leave_board(juliet)
    romeo = player.characters[1]
    romeo.dead = True

    player.despawn(romeo)

    new_juliet = next(char for char in player.valid_characters() if char.id == 'SBB_CHARACTER_JULIET')
    assert (new_juliet.attack, new_juliet.health) == (juliet._base_attack + 7, juliet._base_health + 7)
