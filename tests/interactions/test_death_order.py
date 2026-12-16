"""
What happens when characters die, in the order the game's logs show it (action.die_together, combat.attack): the dead
leave the board together, an attack's slay plays, then the effects watching for deaths, each with what it sets off,
then the Last Breaths. And the cards whose fixes came with it (Three of Swords, The Great Pumpkin, Shoulder Faeries,
Banner of Command, Trojan Donkey).
"""
import random

from sbbbattlesim import fight
from sbbbattlesim.action import Aura
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player

BOOTS = '''SBB_TREASURE_HERMES'BOOTS'''


class PreferRandom(random.Random):
    """Picks the first choice `prefer` accepts (any choice otherwise, seeded)."""

    def __init__(self, prefer):
        super().__init__(0)
        self.prefer = prefer

    def choice(self, seq):
        return next((x for x in seq if self.prefer(x)), None) or super().choice(seq)


def events_of(fight_args, **kwargs):
    events = []
    fight(*fight_args, observer=lambda kind, **d: events.append((kind, d)), **kwargs)
    return events


def test_a_summon_takes_the_slot_of_a_character_that_died_in_the_same_attack():
    """A Trojan Donkey hurt by the same effect that follows an attack summons into the slot the attack's dead left.
    (Fight 57: Mama Bear and Brave Princess trade, Ancient Sarcophagus hits a Trojan Donkey.)"""
    player = make_player(
        characters=[make_character(position=1, attack=10, health=10, tribes=[Tribe.EVIL])],
        treasures=[BOOTS, 'SBB_TREASURE_ANCIENTSARCOPHAGUS'],
    )
    enemy = make_player(
        level=2,
        characters=[make_character(position=1, attack=10, health=10)]
                   + [make_character(id='SBB_CHARACTER_TROJANDONKEY', position=2, attack=0, health=40)]
                   + [make_character(position=p, attack=0, health=40) for p in range(3, 8)],
    )
    fight(player, enemy, limit=1, rng=PreferRandom(lambda x: getattr(x, 'position', 0) == 1 or getattr(x, 'id', '') == 'SBB_CHARACTER_TROJANDONKEY'))

    summoned = enemy.characters[1]
    assert summoned is not None and not summoned.dead and summoned.id not in ('', 'SBB_CHARACTER_TROJANDONKEY')


def test_a_last_breath_summons_into_a_slot_freed_by_the_same_attack():
    """A Last Breath's summon can use a slot that a fighter of the same attack has already left.
    (Fight 56: Wizard's Familiar and Puff Puff (slot 1) trade, the Sarcophagus kills Princess Peep (slot 7), and her
    Sheep go to 7 and 1.)"""
    player = make_player(
        characters=[make_character(position=1, attack=10, health=10, tribes=[Tribe.EVIL])],
        treasures=[BOOTS, 'SBB_TREASURE_ANCIENTSARCOPHAGUS'],
    )
    enemy = make_player(
        characters=[make_character(position=1, attack=10, health=10)]
                   + [make_character(position=p, attack=0, health=40) for p in range(2, 7)]
                   + [make_character(id='SBB_CHARACTER_PRINCESSPEEP', position=7, attack=1, health=1)],
    )
    fight(player, enemy, limit=1, rng=PreferRandom(lambda x: getattr(x, 'position', 0) == 1 or getattr(x, 'id', '') == 'SBB_CHARACTER_PRINCESSPEEP'))

    assert enemy.characters[7].id == 'SBB_CHARACTER_SHEEP'
    assert enemy.characters[1] is not None and enemy.characters[1].id == 'SBB_CHARACTER_SHEEP'


def test_last_breaths_come_after_the_effects_watching_for_deaths():
    """What a death sets off (Ancient Sarcophagus) plays before the Last Breaths of the characters that died with it.
    (Fight 47: Empress Pea attacks Cupid and both die. Here a Princess Peep attacks: her Sheep come after the
    Sarcophagus.)"""
    player = make_player(
        characters=[make_character(position=1, attack=1, health=1, tribes=[Tribe.EVIL])],
        treasures=['SBB_TREASURE_ANCIENTSARCOPHAGUS'],
    )
    enemy = make_player(
        characters=[make_character(id='SBB_CHARACTER_PRINCESSPEEP', position=1, attack=1, health=1),
                    make_character(position=5, attack=0, health=3)],
        treasures=[BOOTS],
    )
    events = events_of((player, enemy), limit=1)

    kinds = [(kind, getattr(d.get('source'), 'id', None)) for kind, d in events]
    sarcophagus = kinds.index(('damage', 'SBB_TREASURE_ANCIENTSARCOPHAGUS'))
    first_sheep = next(i for i, (kind, d) in enumerate(events) if kind == 'summon')
    assert sarcophagus < first_sheep
    deaths = [d['character'] for kind, d in events if kind == 'death']
    assert [char.position for char in deaths][:2] == [1, 1]  # (both fighters, before anything else dies)


def test_an_aura_ends_when_its_character_dies_before_the_deaths_play_out():
    """The dead have left the board, and their auras ended, before what their deaths set off plays.
    (Fight 60: Vain-Pire and Soltak Ancient trade, and the Sarcophagus hurts the character behind Soltak, who no
    longer protects it.)"""
    player = make_player(
        characters=[make_character(position=1, attack=10, health=10, tribes=[Tribe.EVIL])],
        treasures=[BOOTS, 'SBB_TREASURE_ANCIENTSARCOPHAGUS'],
    )
    enemy = make_player(
        characters=[make_character(id='SBB_CHARACTER_SOLTAKANCIENT', position=1, attack=10, health=5),
                    make_character(position=5, attack=1, health=2)],
    )
    fight(player, enemy, limit=1)

    assert enemy.characters[5] is None


def test_the_dead_keep_the_stats_they_died_with():
    """An aura (or support) that ends after a character died doesn't come off it; it does off the living.
    (Fight 47: Empress Pea's Last Breath gave her full Attack, though a character supporting her died before it
    played.)"""
    player = make_player(characters=[make_character(position=1, attack=5, health=5),
                                     make_character(position=2, attack=5, health=5)])
    dead, alive = player.characters[1], player.characters[2]
    aura = Aura(source=dead, attack=3)
    aura.execute(dead, alive)
    dead.dead = True
    player.leave_board(dead)

    aura.roll_back()

    assert (dead.attack, alive.attack) == (8, 5)


def test_a_slay_plays_after_its_dead_attacker_left_the_board():
    """A slay plays after its attacker, dead in the trade, has left the board: a Southern Siren that died slaying
    summons its copy into its own slot. (Fight 19 of the log of 2026-12-08.)"""
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_LOBO', position=3, attack=10, health=10),
                    make_character(position=1, attack=0, health=50), make_character(position=2, attack=0, health=50)],
        treasures=[BOOTS],
    )
    enemy = make_player(characters=[make_character(id='SBB_CHARACTER_NIAN,THESEATERROR', position=1, attack=19,
                                                   health=10)])
    player._attack_slot = None
    # (the Siren is the first that can attack: the others have no Attack)
    fight(player, enemy, limit=1)

    assert player.characters[3] is not None and player.characters[3].id == 'SBB_CHARACTER_NIAN,THESEATERROR'


def test_a_dead_attacker_with_a_last_breath_holds_its_slot_while_its_slays_play():
    """An attacker that dies slaying leaves at once, unless it has a Last Breath: that one holds its slot until its
    slays have played (the Siren above, with none, had left: its copy took the slot). Here the Trophy Hunter's Last
    Breath slay: the slay's Sheep go around the dead attacker's slot, then its Last Breath's Sheep into it. (Fight 56: a Princess Peep that died slaying.)"""
    player = make_player(
        hero='SBB_HERO_MILITARYLEADER',
        characters=[make_character(id='SBB_CHARACTER_PRINCESSPEEP', position=1, attack=5, health=1)],
        treasures=[BOOTS],
    )
    enemy = make_player(characters=[make_character(position=1, attack=5, health=1)])
    events = events_of((player, enemy), limit=1)

    slots = [d['character'].position for kind, d in events if kind == 'summon']
    assert slots == [2, 3, 4, 1, 5, 6]


def test_three_of_swords_gives_summons_in_any_slot_its_attack():
    """Three of Swords ("Your characters have +3 Attack") applies to characters summoned into any slot.
    (Fight 48: a Statue that Medusa made was 3/6.)"""
    player = make_player(
        characters=[make_character(position=1, attack=0, health=50),
                    make_character(id='SBB_CHARACTER_BLACKCAT', position=2, attack=4, health=1)],
        treasures=['SBB_TREASURE_SURGINGSTONE'],
    )
    enemy = make_player(characters=[make_character(position=1, attack=5, health=5)], treasures=[BOOTS])
    fight(player, enemy, limit=1, rng=PreferRandom(lambda x: getattr(x, 'position', 0) == 2))

    cat = player.characters[2]
    assert cat.id == 'SBB_CHARACTER_CAT'
    assert (cat.attack, cat.health) == (4, 1)


def test_the_great_pumpkin_summons_for_itself_first_then_in_order_of_death_the_highest_levels():
    """With more dead than room: a level 5 in the Pumpkin's slot first, then for the others in the order they died,
    the 1s that died last left out. (Fight 60: 9 Evil characters dead, levels 6, 5, 5, 4 and five 1s, 6 free slots.)"""
    player = make_player(
        characters=[make_character(position=6, attack=1, health=1),
                    make_character(id='SBB_CHARACTER_PUMPKINKING', position=7, attack=10, health=10,
                                   tribes=['evil', 'monster'])],
    )
    enemy = make_player()
    player.opponent, enemy.opponent = enemy, player
    for card, slot in (('SBB_CHARACTER_CUPID', 2), ('SBB_CHARACTER_CAT', 2), ('SBB_CHARACTER_CAT', 2),
                       ('SBB_CHARACTER_CAT', 2), ('SBB_CHARACTER_CAT', 4), ('SBB_CHARACTER_CUPID', 3),
                       ('SBB_CHARACTER_CAT', 1), ('SBB_CHARACTER_MEDUSA', 5)):
        dead = character_registry[card].new(player=player, position=slot, golden=False)
        dead.dead = True
        player.leave_board(dead)
    pumpkin = player.characters[7]
    pumpkin.dead = True
    summoned = []
    player.observer = lambda kind, **d: summoned.append(d['character']) if kind == 'summon' else None

    player.despawn(pumpkin)

    assert [(char.position, char._level) for char in summoned] == [(7, 5), (2, 4), (3, 1), (4, 1), (1, 4), (5, 3)]
    assert all(Tribe.EVIL in char.tribes for char in summoned)


def test_shoulder_faeries_take_the_strongest_evils_attack_in_place_of_their_own():
    """Shoulder Faeries take the strongest Evil's Attack in place of their own, and Three of Swords adds to that; with
    no Good character their Health stays. (Fight 21: Wombats in Disguise (16/13) summoned them 17/14; 16 Attack from
    the strongest Evil, +3: 35/14.)"""
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_WOMBATSINDISGUISE', position=1, attack=16, health=13,
                                   tribes=['animal']),
                    make_character(id='SBB_CHARACTER_THREEBIGPIGS', position=7, attack=16, health=7,
                                   tribes=['evil', 'animal'])],
        treasures=[BOOTS, 'SBB_TREASURE_SURGINGSTONE'],
        level=5,
    )
    enemy = make_player(characters=[make_character(position=1, attack=20, health=20)])
    fight(player, enemy, limit=1,
          rng=PreferRandom(lambda x: getattr(x, 'id', '') == 'SBB_CHARACTER_GOODANDEVILSISTERS'))

    faeries = player.characters[1]
    assert faeries.id == 'SBB_CHARACTER_GOODANDEVILSISTERS'
    assert (faeries.attack, faeries.health) == (35, 14)


def test_banner_of_command_supports_only_the_front_row():
    """Banner of Command: the back row supports the whole front row, and only the front row. (Fight 60: a Statue that
    Medusa made of a back row Lady of the Lake got the other Lady's support.)"""
    player = make_player(
        characters=[make_character(id='SBB_CHARACTER_GRUMBLEGORE', position=5, attack=1, health=1)],
        treasures=['SBB_TREASURE_BANNEROFCOMMAND'],
    )
    front, back = (character_registry['SBB_CHARACTER_CAT'].new(player=player, position=0, golden=False)
                   for _ in range(2))
    player.summon(2, [front])
    player.summon(6, [back])

    assert (front.attack, back.attack) == (11, 1)


class CountingRandom(random.Random):
    def __init__(self):
        super().__init__(0)
        self.donkey = 0

    def choice(self, seq):
        import sys
        if 'TROJANDONKEY' in sys._getframe(1).f_globals.get('__name__', ''):
            self.donkey += 1
        return super().choice(seq)


def test_a_trojan_donkey_with_no_room_picks_nothing():
    """A summon that finds no room picks nothing. (A pick for it took the card the replay steered a later summon to;
    see also test_board_rules.)"""
    player = make_player(characters=[make_character(position=1, attack=1, health=10)], treasures=[BOOTS])
    enemy = make_player(
        level=3,
        characters=[make_character(id='SBB_CHARACTER_TROJANDONKEY', position=p, attack=0, health=40)
                    for p in range(1, 8)],
    )
    rng = CountingRandom()
    fight(player, enemy, limit=1, rng=rng)

    assert rng.donkey == 0
