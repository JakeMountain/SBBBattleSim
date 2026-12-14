"""
Rules about what is on the board: a random summon needs room, a transform needs the character to still be there, a
quest stops counting once done, and a requirement for the player-level events of a character (Event.board_only).
"""
import random

import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnSummon
from tests import make_character, make_player

BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''


class CountingRandom(random.Random):
    def __init__(self):
        super().__init__(0)
        self.picks = 0

    def choice(self, seq):
        self.picks += 1
        return super().choice(seq)


def board_with(card_id, others, **kwargs):
    """A player with `card_id` in slot 1 and `others` more characters after it, ready for the card's trigger."""
    player = make_player(
        level=6,
        characters=[make_character(id=card_id, position=1, attack=3, health=3, **kwargs)]
                   + [make_character(position=slot, attack=1, health=50) for slot in range(2, 2 + others)],
    )
    enemy = make_player(characters=[make_character(position=1, attack=1, health=50)])
    player.rng = enemy.rng = CountingRandom()
    player.prepare_combat()
    enemy.prepare_combat()
    player.opponent, enemy.opponent = enemy, player
    return player


def run_ability(player, kind):
    """Plays the card's own ability once (its Last Breath, or a Trojan Donkey surviving damage)."""
    card = player.characters[1]
    for event in list(card._events[kind]):
        event.handle(stack=None, reason=None)


SUMMONERS = (
    ('SBB_CHARACTER_TROJANDONKEY', 'OnDamagedAndSurvived'),
    ('SBB_CHARACTER_PUMPKINKING', 'OnDeath'),
    ('SBB_CHARACTER_WOMBATSINDISGUISE', 'OnDeath'),
)


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('card_id, kind', SUMMONERS)
def test_a_random_summon_with_no_room_picks_nothing_and_changes_nothing(card_id, kind, golden):
    """A pick made for a summon that found no room took the card that a replay had steered the next summon to."""
    player = board_with(card_id, others=6, tribes=['evil', 'animal'], golden=golden)
    before = [(char.id, char.attack, char.health) for char in player.valid_characters()]

    run_ability(player, kind)

    assert player.rng.picks == 0
    assert [(char.id, char.attack, char.health) for char in player.valid_characters()] == before


@pytest.mark.parametrize('card_id, kind', SUMMONERS)
def test_a_random_summon_with_room_picks_and_summons_one(card_id, kind):
    player = board_with(card_id, others=3, tribes=['evil', 'animal'])
    before = len(player.valid_characters())

    run_ability(player, kind)

    assert player.rng.picks == 1
    assert len(player.valid_characters()) == before + 1


# --- transforms -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('left', ('died', 'was already transformed'))
def test_a_transform_does_nothing_when_the_character_is_no_longer_there(left):
    """A Polywoggle that died in its trade doesn't turn what has been summoned into its slot into something else."""
    player = make_player(characters=[make_character(position=1, attack=1, health=1),
                                     make_character(position=2, attack=1, health=1)])
    player.prepare_combat()
    old = player.characters[1]
    occupant = character_registry['SBB_CHARACTER_SHEEP'].new(player=player, position=1, golden=False)
    if left == 'died':
        old.dead = True
        player.despawn(old)
        player.summon(1, [occupant])  # (a Last Breath's summon into the slot it left)
    else:
        player.transform(old, occupant)
    player.transform(old, character_registry['SBB_CHARACTER_PIG'].new(player=player, position=1, golden=False))

    assert player.characters[1] is occupant


def test_a_transform_replaces_the_character_in_its_slot():
    player = make_player(characters=[make_character(position=1, attack=1, health=1)])
    player.prepare_combat()
    old = player.characters[1]
    pig = character_registry['SBB_CHARACTER_PIG'].new(player=player, position=1, golden=False)

    player.transform(old, pig)

    assert player.characters[1] is pig and player.characters[1].attack == 10


def test_a_polywoggle_that_dies_in_its_trade_does_not_transform():
    player = make_player(
        level=3,
        characters=[make_character(id='SBB_CHARACTER_POLYWOGGLE', position=1, attack=1, health=1, tribes=['animal'])],
        treasures=[BOOTS],
    )
    enemy = make_player(characters=[make_character(position=1, attack=1, health=1)])
    fight(player, enemy, limit=1)

    assert player.characters[1] is None


# --- quests -----------------------------------------------------------------------------------------------------

def step_slay(player, card):
    card('OnAttackAndKill', killed_character=card, reason=ActionReason.SLAY)


def step_survive(player, card):
    card('OnDamagedAndSurvived', damage=1, reason=ActionReason.DAMAGE_AND_SURVIVE, action=None)


def step_spell(player, card):
    player('OnSpellCast', caster=player, spell='SBB_SPELL_HERMESMAGICBEANS', target=None)


QUESTS = (
    ('SBB_CHARACTER_QUESTINGPRINCESS', 3, step_slay),  # Brave Princess: slay 3 enemies
    ('SBB_CHARACTER_VENGEFULGODMOTHER', 4, step_survive),  # The Nutcracker: survive damage 4 times
    ('SBB_CHARACTER_CINDER-ELLA', 4, step_spell),  # cast 4 spells
)


@pytest.mark.parametrize('card_id, needed, step', QUESTS)
def test_a_completed_quest_stops_counting(card_id, needed, step):
    player = make_player(characters=[make_character(id=card_id, position=1, attack=30, health=30,
                                                    quest_counter=needed)])
    player.prepare_combat()
    card = player.characters[1]

    for done in range(needed + 5):
        step(player, card)
        if done + 1 < needed:
            assert card not in player.completed_quests
            assert card.quest_counter == needed - done - 1

    assert player.completed_quests == [card]
    assert card.quest_counter == 0


@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('card_id, needed, step', QUESTS)
def test_a_quest_progresses_while_the_card_has_one_golden_or_not(card_id, needed, step, golden):
    """The quest is the counter the game logs (`Counter:N`), not the card: a golden offered in the shop still has one
    (`Flags:+G Counter:3`) and progresses it; one made by tripling has none and progresses nothing."""
    for counter, expected in ((needed, needed - 1), (0, 0)):
        player = make_player(characters=[make_character(id=card_id, position=1, attack=30, health=30, golden=golden,
                                                        quest_counter=counter)])
        player.prepare_combat()
        card = player.characters[1]

        step(player, card)

        assert card.quest_counter == expected
        assert player.completed_quests == []


SLAY_QUESTERS = ('SBB_CHARACTER_QUESTINGPRINCESS', 'SBB_CHARACTER_LANCELOT')


@pytest.mark.parametrize('quest_counter', (0, 2))
@pytest.mark.parametrize('golden', (False, True))
@pytest.mark.parametrize('card_id', SLAY_QUESTERS)
def test_a_quest_characters_slay_ability_works_with_or_without_a_quest(card_id, golden, quest_counter):
    """A quest is only progress towards a reward; the card's Slay is its own ability. Brave Princess ("Quest: I Slay
    3 enemies") is a Slay character golden or not, quest left or not: Bad Moon gives her +1/+2 per Slay trigger (and
    Cloak of the Assassin counts her: test_cloak_of_the_assassin). The game logged 2 Bad Moon buffs per golden Brave Princess kill
    under Celestial Tiger (game.log 2026-12-14, fights 23 and 24)."""
    player = make_player(
        raw=True,
        characters=[make_character(id=card_id, position=1, attack=30, health=30, golden=golden,
                                   quest_counter=quest_counter)],
        treasures=['SBB_TREASURE_BADMOON'],
    )
    enemy = make_player(raw=True, characters=[make_character(id='Enemy', attack=0, health=1)])
    fight(player, enemy)

    card = player.characters[1]
    own_slay = {'SBB_CHARACTER_QUESTINGPRINCESS': 0, 'SBB_CHARACTER_LANCELOT': 4 if golden else 2}[card_id]
    assert (card.attack, card.health) == (30 + 1 + own_slay, 30 + 2 + own_slay)


def test_lancelots_quest_progresses_once_per_brawl():
    """"I have at least 25 Attack or Health during a brawl": a quest of several brawls, so one step however often it
    is reached."""
    player = make_player(characters=[make_character(id='SBB_CHARACTER_LANCELOT', position=1, attack=30, health=30,
                                                    quest_counter=3)])
    player.prepare_combat()
    lancelot = player.characters[1]

    for _ in range(5):
        Buff(reason=ActionReason.LANCELOT_SLAY, source=lancelot, attack=1, health=1).execute(lancelot)

    assert lancelot.quest_counter == 2


def test_a_character_putting_an_event_on_its_player_must_say_whether_it_needs_the_board():
    """Forgetting it would make the ability keep working after the character died (it used to be guessed)."""
    player = make_player(characters=[make_character(id='SBB_CHARACTER_PROSPERO', position=1)])
    card = player.characters[1]

    with pytest.raises(ValueError):
        player.register(OnSummon, source=card)
    player.register(OnSummon, source=card, board_only=True)
