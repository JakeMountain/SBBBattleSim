import pytest

from sbbbattlesim import fight
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDamagedAndSurvived
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player


def test_angry_fallingstars():
    player = make_player(
        characters=[
            make_character(
                id="SBB_CHARACTER_DWARFMINER", position=1, attack=1, health=2, tribes=[Tribe.DWARF]
            ),
            make_character(position=6, attack=1, health=1, tribes=[Tribe.DWARF]),
        ],
    )
    enemy = make_player(
        spells=["SBB_SPELL_FALLINGSTARS"]
    )
    fight(player, enemy, limit=2)


    assert (player.characters[6].attack, player.characters[6].health) == (3, 2)


def test_donkey_fallingstars():
    player = make_player(
        characters=[
            make_character(position=1, attack=1, health=2),
            make_character(position=2, attack=1, health=2),
            make_character(position=3, attack=1, health=2),
            make_character(position=4, attack=1, health=2),
            make_character(position=6, attack=1, health=2),
            make_character(position=7, attack=1, health=2),
        ],
    )
    enemy = make_player(
        spells=["SBB_SPELL_FALLINGSTARS"]
    )

    class FakeTrojanDonkeySummon(OnDamagedAndSurvived):

        def handle(self, *args, **kwargs):
            summon = character_registry["SBB_CHARACTER_DARKWOODCREEPER"].new(
                player=self.manager.player,
                position=self.manager.position,
                golden=False
            )
            self.manager.player.summon(self.manager.position, [summon])

    player.characters[3].register(FakeTrojanDonkeySummon)
    fight(player, enemy, limit=2)

    for pos in range(1, 8):
        char = player.characters[pos]
        if pos <= 3:
            assert char.attack == 1, pos
            assert char.health == 1, pos
        elif pos == 5:
            assert char.attack == 0
            assert char.health == 3
        else:
            assert char.attack == 2
            assert char.health == 1


HITS_EVERYONE = pytest.mark.parametrize(
    'hits_everyone', (dict(spells=['SBB_SPELL_FALLINGSTARS']), dict(treasures=['SBB_TREASURE_RINGOFMETEORS'])),
    ids=('falling_stars', 'ring_of_meteors'))
SHEEP = 'SBB_CHARACTER_SHEEP'


@HITS_EVERYONE
@pytest.mark.parametrize('golden', (False, True))
def test_a_donkey_with_room_summons_at_once_before_the_effects_deaths(hits_everyone, golden):
    """Rule (combat-trigger-order.md, TO-031): a Donkey hurt by an effect that hits several characters summons at once
    if its side has room, before the rest of the hits and before the deaths: the summon takes the free slot ahead of a
    Last Breath's summon, and the effect, whose targets were picked when it began, doesn't hurt it. (A played fight:
    the Baby Dragon a Donkey summoned took the last slot, and Princess Peep's Sheep found room for only one.)"""
    player = make_player(level=3, characters=[
        make_character(id='SBB_CHARACTER_TROJANDONKEY', position=1, attack=1, health=2, golden=golden),
        make_character(id='SBB_CHARACTER_PRINCESSPEEP', position=2, attack=1, health=1),
        *(make_character(position=pos, attack=1, health=3) for pos in (3, 4, 5, 6)),
    ])
    enemy = make_player(**hits_everyone)

    fight(player, enemy, limit=0)

    summoned = player.characters[7]
    assert summoned is not None and summoned.id != SHEEP
    assert player.characters[2].id == SHEEP
    assert [char.id for char in player.valid_characters()].count(SHEEP) == 1
    assert summoned.health == summoned.max_health


@HITS_EVERYONE
@pytest.mark.parametrize('dying, donkey_summons', (
    (('SBB_CHARACTER_PRINCESSPEEP',), False),  # her Sheep take the slot she left
    (('', ''), True),  # two plain deaths leave two slots
    (('SBB_CHARACTER_PRINCESSPEEP', ''), False),  # her three Sheep fill both slots
), ids=('peep', 'two_plain', 'peep_and_plain'))
def test_a_donkey_on_a_full_board_summons_after_the_effects_deaths_and_last_breaths(hits_everyone, dying,
                                                                                    donkey_summons):
    """Rule (TO-031): a Donkey hurt by an effect that hits several characters, with no room on its side, summons once
    the deaths that effect caused and their Last Breaths have played, into a slot still free, if there is one.
    (Played fights: a full board's Donkeys summoned after Black Cat's Cat, into the slots the stars freed.)"""
    dying_positions = (2, 3)[:len(dying)]
    characters = [make_character(id='SBB_CHARACTER_TROJANDONKEY', position=4, attack=1, health=2)]
    characters += [make_character(id=card, position=pos, attack=1, health=1)
                   for card, pos in zip(dying, dying_positions)]
    characters += [make_character(position=pos, attack=1, health=3)
                   for pos in (1, 2, 3, 5, 6, 7) if pos not in dying_positions]
    player = make_player(level=3, characters=characters)
    enemy = make_player(**hits_everyone)

    fight(player, enemy, limit=0)

    on_board = [char.id for char in player.valid_characters()]
    sheep = on_board.count(SHEEP)
    if donkey_summons:  # 7 - 2 dead + the Donkey's summon, in a slot the dead left
        assert len(on_board) == 6 and sheep == 0
        assert sum(player.characters[pos] is not None for pos in dying_positions) == 1
    else:
        assert len(on_board) == 7
        assert sheep == len(dying)  # the Last Breath's Sheep filled every freed slot


def test_donkey_fallingstars_summondragon():
    player = make_player(
        characters=[
            make_character(position=1, attack=0, health=2),
        ],
    )
    enemy = make_player(
        characters=[
            make_character(health=5)
        ],
        spells=["SBB_SPELL_FALLINGSTARS"]
    )

    class FakeTrojanDonkeySummon(OnDamagedAndSurvived):

        def handle(self, *args, **kwargs):
            summon = character_registry["SBB_CHARACTER_LIGHTNINGDRAGON"].new(
                player=self.manager.player,
                position=self.manager.position,
                golden=False
            )
            self.manager.player.summon(self.manager.position, [summon])

    player.characters[1].register(FakeTrojanDonkeySummon)
    fight(player, enemy, limit=0)

    assert enemy.characters[1] is None
    assert player.graveyard[0]._action_history[-1].source == enemy.graveyard[0]

