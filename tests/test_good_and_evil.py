"""
What Good and Evil are, under the effects that change them: Beauty, Crown of Atlas, Corrupted Heartwood, Beauty's
Influence.

The rules (docs/combat-trigger-order.md, section 5, "Good and Evil"):
- Beauty: "All your characters are Good. Your abilities that affect Evil characters affect Good characters." Every
  character of Beauty's side is Good and Evil, the Neutral and tribeless ones included, and so is every character that
  arrives there mid-fight. The logs show it: each character of a Beauty board carries both (a Dwarf "Good,Dwarf,Evil",
  a Statue "Good,Evil"), and a Great Pumpkin under Beauty summoned for a dead Neutral Wizard's Familiar.
- So each of that side's abilities for Good or for Evil characters reaches every character of it, Neutral included.
- Crown of Atlas makes Animals Good and not Evil, Corrupted Heartwood makes Animals and Treants Evil and not Good (the
  logs: an Evil Black Cat under the Crown is "Good,Animal", a Sheep under the Heartwood "Animal,Evil"). Under Beauty
  they are still Good and Evil: Beauty has the last word (a Beauty board with the Heartwood shows its Treants
  "Good,Treant,Evil").
- Beauty's Influence ("Turn an Evil character Good") changes what the character is by itself; its side's tribe auras
  stay on top, and the auras for Good or Evil characters follow the change.
"""
import pytest

from sbbbattlesim import fight
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

BEAUTY = 'SBB_HERO_PRINCESSBELLE'
NO_HERO = 'MISSING HERO'
CROWN = 'SBB_TREASURE_CROWNOFATLAS'
HEARTWOOD = 'SBB_TREASURE_CORRUPTEDHEARTWOOD'
TIME_FLIES = 'SBB_CHARACTER_LEAPFROG'  # (Neutral: Animal)
BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''
GOOD_EVIL = {Tribe.GOOD, Tribe.EVIL}


def tribes(*names):
    return {Tribe(name) for name in names}


def hits_hard_and_first(attack=50):
    """An enemy whose first attack kills the character in slot 1."""
    return make_player(characters=[make_character(attack=attack, health=100000)], treasures=[BOOTS])


# -- Who is Good and who is Evil ------------------------------------------------------------------------------------

# (the card's own tribes, the treasures, the tribes it has without Beauty, and with Beauty)
TRIBE_CASES = {
    'good': (['good', 'royal'], [], tribes('good', 'royal'), tribes('good', 'evil', 'royal')),
    'evil': (['evil', 'monster'], [], tribes('evil', 'monster'), tribes('good', 'evil', 'monster')),
    'neutral': (['dwarf'], [], tribes('dwarf'), tribes('good', 'evil', 'dwarf')),
    'tribeless': ([], [], set(), GOOD_EVIL),
    'neutral_animal_crown': (['animal'], [CROWN], tribes('good', 'animal'), tribes('good', 'evil', 'animal')),
    'evil_animal_crown': (['evil', 'animal'], [CROWN], tribes('good', 'animal'), tribes('good', 'evil', 'animal')),
    'good_treant_heartwood': (['good', 'treant'], [HEARTWOOD], tribes('evil', 'treant'),
                              tribes('good', 'evil', 'treant')),
    'neutral_animal_heartwood': (['animal'], [HEARTWOOD], tribes('evil', 'animal'), tribes('good', 'evil', 'animal')),
}


@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
@pytest.mark.parametrize('case', TRIBE_CASES)
def test_under_beauty_every_character_is_good_and_evil(case, beauty):
    own, treasures, without, under_beauty = TRIBE_CASES[case]
    player = make_player(characters=[make_character(position=5, tribes=own)], treasures=treasures,
                         hero=BEAUTY if beauty else NO_HERO)
    enemy = make_player(characters=[make_character(position=5, tribes=['dwarf'])])
    fight(player, enemy, limit=0)

    assert player.characters[5].tribes == (under_beauty if beauty else without)
    assert enemy.characters[5].tribes == tribes('dwarf')  # (Beauty is about her side's characters)


@pytest.mark.parametrize('crown', (False, True), ids=('', 'crown'))
@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
def test_a_character_that_arrives_under_beauty_is_good_and_evil(beauty, crown):
    # Time Flies (an Animal) comes out of the hand when the character in slot 1 dies.
    player = make_player(characters=[make_character(position=1)], hand=[make_character(
        id=TIME_FLIES, attack=2, health=2, tribes=['animal'])], hero=BEAUTY if beauty else NO_HERO,
        treasures=[CROWN] if crown else [])
    fight(player, hits_hard_and_first(), limit=1)

    arrived = player.characters[1]
    assert arrived.id == TIME_FLIES
    expected = {Tribe.ANIMAL} | (GOOD_EVIL if beauty else {Tribe.GOOD} if crown else set())
    assert arrived.tribes == expected


@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
def test_a_character_transformed_under_beauty_is_good_and_evil(beauty):
    # The enemy's Pigomorph turns the character into a Pig (an Animal). In the log, a Pig made of a Beauty side's
    # Juliet then got Good Boy's Last Breath ("your other Good characters"): shared log ff48249d s7e9c84, fight 13.
    player = make_player(characters=[make_character(position=1, tribes=['good', 'royal'])],
                         hero=BEAUTY if beauty else NO_HERO)
    enemy = make_player(spells=['SBB_SPELL_PIGOMORPH'])
    fight(player, enemy, limit=0)

    pig = player.characters[1]
    assert pig.id == 'SBB_CHARACTER_PIG'
    assert pig.tribes == {Tribe.ANIMAL} | (GOOD_EVIL if beauty else set())


# -- Abilities for Good or Evil characters reach every character of Beauty's side ------------------------------------

# What a Neutral Time Flies (2/2) is when it arrives with this on its side: (characters in the back, treasures, its
# stats with Beauty, without)
ARRIVAL_CASES = {
    'dancing_sword': ([], ['SBB_TREASURE_SHARPENINGSTONE'], (3, 3), (2, 2)),  # Your Evil characters have +1/+1
    'fountain_of_youth': ([], ['SBB_TREASURE_FOUNTAINOFYOUTH'], (3, 3), (2, 2)),  # Your Good characters have +1/+1
    'labyrinth_minotaur': (  # Your other Evil characters have +1 Attack
        [make_character(id='SBB_CHARACTER_LABYRINTHMINOTAUR', position=7, tribes=['evil', 'monster'])], [],
        (3, 2), (2, 2)),
    'zebracorn': (  # Your other Good characters have +1 Health
        [make_character(id='SBB_CHARACTER_HELPFULGODMOTHER', position=7, tribes=['good', 'animal'])], [],
        (2, 3), (2, 2)),
    'fairy_godmother': (  # Your other Good characters have +2/+2
        [make_character(id='SBB_CHARACTER_FAIRYGODMOTHER', position=7, tribes=['good', 'fairy', 'mage'])], [],
        (4, 4), (2, 2)),
    'good_witch': (  # Good Support: +2/+3
        [make_character(id='SBB_CHARACTER_GOODWITCHOFTHENORTH', position=5, tribes=['good', 'mage'])], [],
        (4, 5), (2, 2)),
    'wicked_witch': (  # Evil Support: +3/+2
        [make_character(id='SBB_CHARACTER_WICKEDWITCHOFTHEWEST', position=5, tribes=['evil', 'mage'])], [],
        (5, 4), (2, 2)),
}


@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
@pytest.mark.parametrize('case', ARRIVAL_CASES)
def test_under_beauty_an_aura_or_support_for_good_or_evil_characters_reaches_a_neutral_one(case, beauty):
    back, treasures, with_beauty, without = ARRIVAL_CASES[case]
    player = make_player(characters=[make_character(position=1), *back], treasures=treasures,
                         hand=[make_character(id=TIME_FLIES, attack=2, health=2, tribes=['animal'], own_stats=True)],
                         hero=BEAUTY if beauty else NO_HERO)
    fight(player, hits_hard_and_first(), limit=1)

    arrived = player.characters[1]
    assert arrived.id == TIME_FLIES
    assert (arrived.attack, arrived.health) == (with_beauty if beauty else without)


@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
def test_under_beauty_queen_of_hearts_grows_when_a_neutral_character_dies(beauty):
    # "When one of your Evil characters dies, I gain +2/+2 this brawl."
    player = make_player(characters=[make_character(position=1, tribes=['dwarf']),
                                     make_character(id='SBB_CHARACTER_QUEENOFHEARTS', position=5,
                                                    tribes=['evil', 'royal'])],
                         hero=BEAUTY if beauty else NO_HERO)
    fight(player, hits_hard_and_first(), limit=1)

    queen = player.characters[5]
    assert (queen.attack, queen.health) == ((3, 3) if beauty else (1, 1))


@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
def test_under_beauty_good_boy_gives_a_neutral_character_his_stats(beauty):
    # "Last Breath: Give your other Good characters my Attack and Health this brawl."
    player = make_player(characters=[make_character(id='SBB_CHARACTER_GOODBOY', position=1, attack=5, health=1,
                                                    tribes=['good', 'animal']),
                                     make_character(position=5, attack=1, health=1, tribes=['dwarf'])],
                         hero=BEAUTY if beauty else NO_HERO)
    fight(player, hits_hard_and_first(), limit=1)

    other = player.characters[5]
    assert (other.attack, other.health) == ((6, 2) if beauty else (1, 1))


PUMPKIN = 'SBB_CHARACTER_PUMPKINKING'


@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
def test_under_beauty_the_great_pumpkin_summons_for_a_dead_neutral_character(beauty):
    # "Last Breath: For each of your dead Evil characters, summon a random lower level Evil character" (a Cat for a
    # level 1 or 2). In the log a Great Pumpkin under Beauty summoned a Cat where a Neutral Wizard's Familiar had died
    # (shared log 0e4ee183, fight 13). Here a Neutral character in slot 1 dies, then the Pumpkin in slot 5.
    player = make_player(characters=[make_character(position=1, attack=0, health=1, tribes=['dwarf']),
                                     make_character(id=PUMPKIN, position=5, attack=0, health=1,
                                                    tribes=['evil', 'monster'])],
                         hero=BEAUTY if beauty else NO_HERO)
    events = []
    fight(player, hits_hard_and_first(), limit=-1,
          observer=lambda kind, character=None, **_: events.append((kind, character)))

    # (what arrived from the Pumpkin's death to the next attack)
    pumpkin_died = next(i for i, (kind, char) in enumerate(events) if kind == 'death' and char.id == PUMPKIN)
    after = events[pumpkin_died + 1:]
    summoned = [(char.position, char.id) for kind, char in after[:[kind for kind, _ in after].index('attack')]
                if kind == 'summon']
    assert summoned[0][0] == 5  # (the Pumpkin's own, for itself)
    assert summoned[1:] == ([(1, 'SBB_CHARACTER_CAT')] if beauty else [])


@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
def test_under_beauty_shoulder_faeries_read_every_character(beauty):
    # "I have the Attack of your strongest Evil character and the Health of your healthiest Good character." A Neutral
    # 10/10 and a Good 3/7: under Beauty both are Good and Evil. (Mirror Mirror summons a 1/1 copy of the Faeries.)
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_GOODANDEVILSISTERS', position=1, tribes=['fairy']),
                    make_character(position=5, attack=3, health=7, tribes=['good', 'egg']),
                    make_character(position=6, attack=10, health=10, tribes=['animal'])],
        treasures=['SBB_TREASURE_MIRRORUNIVERSE'], hero=BEAUTY if beauty else NO_HERO)
    fight(player, hits_hard_and_first(attack=200), limit=1)

    faeries = player.characters[1]
    assert faeries.id == 'SBB_CHARACTER_GOODANDEVILSISTERS'
    assert (faeries.attack, faeries.health) == ((10, 10) if beauty else (1, 7))


# -- Beauty's Influence ---------------------------------------------------------------------------------------------

INFLUENCE = "SBB_SPELL_BELLE'SINFLUENCE"


@pytest.mark.parametrize('beauty', (True, False), ids=('beauty', 'no_beauty'))
def test_beauty_s_influence_turns_a_character_good_under_its_side_s_tribe_auras(beauty):
    # "Turn an Evil character Good and give it +4 Health permanently." Without Beauty the character stops being Evil,
    # and Dancing Sword's +1/+1 ("Your Evil characters") leaves it. Under Beauty it is still Good and Evil, and keeps
    # it. (The board is the fight's start, Dancing Sword's +1/+1 already in its 5/5. The spell is cast mid-fight, as
    # Monster Book's Last Breath casts one.)
    player = make_player(characters=[make_character(position=5, attack=5, health=5, tribes=['evil', 'monster'])],
                         treasures=['SBB_TREASURE_SHARPENINGSTONE'], hero=BEAUTY if beauty else NO_HERO)
    fight(player, make_player(), limit=0)
    player.cast_spell(INFLUENCE)

    char = player.characters[5]
    assert char.tribes == (tribes('good', 'evil', 'monster') if beauty else tribes('good', 'monster'))
    assert (char.attack, char.health) == ((5, 9) if beauty else (4, 8))
