import random

import pytest

from sbbbattlesim import character_registry, fight, hero_registry, spell_registry, treasure_registry
from sbbbattlesim.events import Event
from sbbbattlesim.start_of_brawl import DOCUMENTED, Setup, StartOfBrawl
from sbbbattlesim.utils import START_OF_FIGHT_SPELLS
from tests import make_character, make_player


class _Picks(random.Random):
    """An rng that records the band choices it is asked to make and makes them with `pick` (the others: seeded)."""
    def __init__(self, pick):
        super().__init__(0)
        self.pick, self.band_choices = pick, []

    def choice(self, seq):
        if seq and isinstance(seq[0], Event):
            self.band_choices.append([event.source.id for event in seq])
            return self.pick(seq)
        return super().choice(seq)


def _robin_and_helm_board(pick):
    """Two characters (3/3 and 4/4), Robin Wood and the Helm of the Ugly Gosling: Robin's +7 and the Helm's +10/+10
    both go to the lowest Attack, so which plays first decides who gets what."""
    player = make_player(
        raw=True,
        characters=[
            make_character(position=1, attack=3, health=3),
            make_character(position=2, attack=4, health=4),
            make_character(id='SBB_CHARACTER_ROBINWOOD', position=5, attack=7, health=10),
        ],
        treasures=['SBB_TREASURE_HELMOFTHEUGLYGOSLING'],
    )
    enemy = make_player(raw=True, characters=[make_character(attack=1, health=100)])
    rng = _Picks(pick)
    fight(player, enemy, limit=0, rng=rng)
    return player, rng


@pytest.mark.parametrize('first,expected', (
    # Robin's +7 to the 3/3, then the Helm's +10/+10 to the 4/4, now the lowest (fixture fight 9)
    ('SBB_CHARACTER_ROBINWOOD', {1: (10, 3), 2: (14, 14)}),
    # the Helm's +10/+10 to the 3/3, then Robin's +7 to the 4/4 (a played fight of 2026-12-14, round 13)
    ('SBB_TREASURE_HELMOFTHEUGLYGOSLING', {1: (13, 13), 2: (11, 4)}),
))
def test_robin_wood_and_the_helm_play_in_a_random_order(first, expected):
    """TO-007: the game plays Robin Wood and the Helm in either order, the same player's same cards differently from
    fight to fight. The fight's rng picks which goes first, so the odds weigh both and a replay can steer it."""
    player, rng = _robin_and_helm_board(lambda seq: next(e for e in seq if e.source.id == first))
    assert set(rng.band_choices[0]) == {'SBB_CHARACTER_ROBINWOOD', 'SBB_TREASURE_HELMOFTHEUGLYGOSLING'}
    assert {pos: (player.characters[pos].attack, player.characters[pos].health) for pos in (1, 2)} == expected


def test_the_random_order_takes_in_both_players_effects():
    """The two players' Robins and Helms are one band: a played fight went Robin (Me), Robin (the opponent), Helm (Me)."""
    def board(robin_health):
        return make_player(raw=True, treasures=['SBB_TREASURE_HELMOFTHEUGLYGOSLING'], characters=[
            make_character(position=1, attack=3, health=3),
            make_character(id='SBB_CHARACTER_ROBINWOOD', position=5, attack=7, health=robin_health)])
    rng = _Picks(lambda seq: seq[0])
    fight(board(10), board(11), limit=0, rng=rng)
    assert len(rng.band_choices[0]) == 4


def test_other_start_of_brawl_bands_keep_their_order():
    """Only Robin and the Helm are picked at random: King Arthur, the Round Table and the spells keep their bands
    (every logged fight has King Arthur before the Helm, and the Helm before the Round Table and spells)."""
    player = make_player(raw=True, characters=[
        make_character(id='SBB_CHARACTER_KINGARTHUR', position=1, attack=3, health=3, golden=True),
        make_character(position=2, attack=1, health=1)],
        treasures=['SBB_TREASURE_HELMOFTHEUGLYGOSLING', 'SBB_TREASURE_THEROUNDTABLE'], spells=['SBB_SPELL_FALLINGSTARS'])
    rng = _Picks(lambda seq: seq[0])
    fight(player, make_player(raw=True, characters=[make_character(attack=1, health=100)]), limit=0, rng=rng)
    assert rng.band_choices == []


def _stats_when_dragon_attacks(treasure, spells=(), dragon_health=1):
    seen = []

    def observer(kind, **details):
        if kind == 'attack':
            seen.append({c.position: (c.attack, c.health) for c in player.valid_characters()})

    player = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_LIGHTNINGDRAGON', position=5, attack=10, health=dragon_health)],
        treasures=[treasure],
        spells=list(spells),
    )
    enemy = make_player(raw=True, characters=[make_character(attack=1, health=100)])
    fight(player, enemy, limit=0, observer=observer)
    return seen


@pytest.mark.parametrize('treasure,dragon_health,expected', (
    ("SBB_TREASURE_JACK'SJUMPINGBEANS", 1, (14, 5)),
    ('SBB_TREASURE_HELMOFTHEUGLYGOSLING', 1, (20, 11)),
    ('SBB_TREASURE_IVORYOWL', 1, (12, 3)),
    ('SBB_TREASURE_THEROUNDTABLE', 1, (10, 10)),
    # the Ring's 1 damage has landed by then (a Dragon with 5 health shows 4)
    ('SBB_TREASURE_RINGOFMETEORS', 5, (10, 4)),
))
def test_lightning_dragon_attacks_after_every_start_of_brawl_treasure(treasure, dragon_health, expected):
    """The Dragon's bonus attack at the start of the brawl comes after the treasures (logged: Jack's Jumping Beans, the
    Helm, the Ivory Owl; the others by the same rule, the Ring's damage included)."""
    seen = _stats_when_dragon_attacks(treasure, dragon_health=dragon_health)
    assert seen and seen[0][5] == expected


def test_lightning_dragon_killed_by_the_start_of_brawl_does_not_attack():
    assert _stats_when_dragon_attacks('SBB_TREASURE_RINGOFMETEORS', dragon_health=1) == []


@pytest.mark.parametrize('spell', ('SBB_SPELL_LIGHTNINGBOLT', 'SBB_SPELL_FALLINGSTARS'))
def test_lightning_dragon_attacks_after_start_of_brawl_spells(spell):
    """A spell cast at the start of the brawl has landed before the flying Dragon picks a target: Lightning Bolt kills
    the back character, so the Dragon hits the front one."""
    defenders = []

    def observer(kind, **details):
        if kind == 'attack':
            defenders.append(details['defender'].position)

    player = make_player(
        raw=True,
        characters=[make_character(id='SBB_CHARACTER_LIGHTNINGDRAGON', position=5, attack=10, health=20)],
        spells=[spell],
    )
    enemy = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=100),
        make_character(position=5, attack=1, health=1),
    ])
    fight(player, enemy, limit=0, observer=observer)

    assert defenders == [1]


# --- the bands ----------------------------------------------------------------------------------------------------

def _registered_start_events(**board):
    player = make_player(**board)
    player.prepare_combat()  # (where the spells of the start are registered)
    return [(kind, event) for kind in ('OnSetup', 'OnStart') for event in player._events.get(kind, ())]


def _every_start_of_brawl_source():
    """(id, the bands its OnSetup / OnStart events are registered at) for every character, treasure and hero."""
    found = {}
    for card_id in character_registry.characters:
        if card_id in ('SBB_CHARACTER_CAPTAINCROC', 'SPAWN_TEST'):  # (need arguments: what the Croc swallowed)
            continue
        quest_counter = character_registry[card_id]._quest_counter  # (a quest's events need a quest to progress)
        found[card_id] = _registered_start_events(characters=[make_character(id=card_id, quest_counter=quest_counter)])
    for card_id in treasure_registry.treasures:
        found[card_id] = _registered_start_events(treasures=[card_id])
    for card_id in hero_registry.heroes:
        found[card_id] = _registered_start_events(hero=card_id)
    return {card_id: events for card_id, events in found.items() if events}


def test_every_start_of_brawl_effect_is_on_a_named_band():
    """No bare numbers: a new start-of-brawl card picks (or adds, with its evidence) a band in start_of_brawl.py."""
    sources = _every_start_of_brawl_source()
    assert sources  # (the registries are loaded)
    for card_id, events in sources.items():
        for kind, event in events:
            band = Setup if kind == 'OnSetup' else StartOfBrawl
            assert isinstance(event.priority, band), f'{card_id} {kind} is at {event.priority!r}, not a {band.__name__} band'

    for spell_id in START_OF_FIGHT_SPELLS:
        assert isinstance(spell_registry[spell_id].priority, StartOfBrawl), spell_id


def test_every_band_says_who_is_in_it_and_how_sure_we_are():
    assert set(DOCUMENTED) == set(Setup) | set(StartOfBrawl)
    for band, (confidence, who) in DOCUMENTED.items():
        assert confidence in ('likely', 'hypothesis') and who, band


@pytest.mark.parametrize('card_id,band', (
    ('SBB_TREASURE_IVORYOWL', StartOfBrawl.IVORY_OWL),
    ('SBB_CHARACTER_ELDERTREANT', StartOfBrawl.HEARTWOOD_ELDER),
    ('SBB_CHARACTER_FORGEMASTERDWARF', StartOfBrawl.LORDY),
    ('SBB_CHARACTER_KINGARTHUR', StartOfBrawl.KING_ARTHUR),
    ('SBB_CHARACTER_KINGTREE', StartOfBrawl.ASHWOOD_ELM),
    ('SBB_CHARACTER_ROBINWOOD', StartOfBrawl.ROBIN_WOOD_AND_HELM),
    ('SBB_TREASURE_HELMOFTHEUGLYGOSLING', StartOfBrawl.ROBIN_WOOD_AND_HELM),
    ('SBB_TREASURE_THEROUNDTABLE', StartOfBrawl.ROUND_TABLE),
    ("SBB_TREASURE_JACK'SJUMPINGBEANS", StartOfBrawl.ORDINARY),
    ('SBB_TREASURE_DECKOFMANYTHINGS', StartOfBrawl.ORDINARY),
    ('SBB_TREASURE_MIRRORUNIVERSE', StartOfBrawl.ORDINARY),
    ('SBB_CHARACTER_LANCELOT', StartOfBrawl.ORDINARY),
    ('SBB_TREASURE_RINGOFMETEORS', StartOfBrawl.RING_OF_METEORS),
    ('SBB_CHARACTER_THEGREATANDPOWERFUL', StartOfBrawl.SNAPSHOT),
    ("SBB_TREASURE_DRACULA'SSABER", Setup.SABER),
    ('SBB_TREASURE_EYESOFARES', Setup.EYE_OF_ARES),
))
def test_each_start_of_brawl_card_is_in_its_band(card_id, band):
    assert {event.priority for _, event in _every_start_of_brawl_source()[card_id]} == {band}


def test_the_spells_you_start_with_are_ordinary_except_poison_apple():
    for spell_id in START_OF_FIGHT_SPELLS:
        expected = StartOfBrawl.POISON_APPLE if spell_id == 'SBB_SPELL_POISONAPPLE' else StartOfBrawl.ORDINARY
        assert spell_registry[spell_id].priority == expected, spell_id


# What the logged fights show (combat-trigger-order.md TO-007, TO-020, TO-030): the first plays before the second.
# (Robin Wood and the Helm: either, at random; see above.)
EVIDENCED_ORDER = (
    ('SBB_CHARACTER_KINGARTHUR', 'SBB_CHARACTER_ROBINWOOD'),
    ('SBB_CHARACTER_ELDERTREANT', 'SBB_CHARACTER_ROBINWOOD'),
    ('SBB_CHARACTER_ROBINWOOD', 'SBB_TREASURE_THEROUNDTABLE'),
    ('SBB_TREASURE_HELMOFTHEUGLYGOSLING', 'SBB_TREASURE_THEROUNDTABLE'),
    ('SBB_CHARACTER_ROBINWOOD', "SBB_TREASURE_JACK'SJUMPINGBEANS"),
    ('SBB_CHARACTER_KINGARTHUR', 'SBB_TREASURE_HELMOFTHEUGLYGOSLING'),
    ('SBB_TREASURE_IVORYOWL', 'SBB_SPELL_DISINTEGRATE'),
    ('SBB_CHARACTER_FORGEMASTERDWARF', 'SBB_SPELL_LIGHTNINGBOLT'),
    ('SBB_TREASURE_HELMOFTHEUGLYGOSLING', 'SBB_SPELL_LIGHTNINGBOLT'),
    ("SBB_TREASURE_JACK'SJUMPINGBEANS", 'SBB_SPELL_LIGHTNINGBOLT'),
)


@pytest.mark.parametrize('first,second', EVIDENCED_ORDER)
def test_the_logged_start_of_brawl_orders_hold(first, second):
    def band(card_id):
        if card_id.startswith('SBB_SPELL'):
            assert card_id in spell_registry
            return spell_registry[card_id].priority
        return max(event.priority for _, event in _every_start_of_brawl_source()[card_id])

    # (a tie plays in the order the effects were created: Jack's Jumping Beans and the Bolt are both ordinary)
    assert band(first) >= band(second)


# --- the order of the start-of-brawl spells -------------------------------------------------------------------------

DECK = 'SBB_TREASURE_DECKOFMANYTHINGS'
BOOTS = "SBB_TREASURE_HERMES'BOOTS"
SHRIVEL, PIGOMORPH, SMITE = 'SBB_SPELL_ENFEEBLEMENT', 'SBB_SPELL_PIGOMORPH', 'SBB_SPELL_DISINTEGRATE'
FALLING_STARS = 'SBB_SPELL_FALLINGSTARS'


class _DeckCasts(random.Random):
    """An rng with which every Deck of Many Things casts `spell_id`."""
    def __init__(self, spell_id):
        super().__init__(0)
        self.spell_id = spell_id

    def choice(self, seq):
        return next((x for x in seq if isinstance(x, type) and x.id == self.spell_id), None) or super().choice(seq)


def _start_spells(first, second, first_attacker_seat):
    """(player, spell) as cast at the start; `first` and `second` are the (held spells, treasures) of the player who
    attacks first and of the other one."""
    def player(spells, treasures):
        return make_player(raw=True, spells=spells, treasures=treasures,
                           characters=[make_character(position=slot, attack=1, health=500) for slot in (1, 2, 5)])
    first, second = player(first[0], first[1] + [BOOTS]), player(*second)
    cast = []
    fight(*((first, second) if first_attacker_seat == 0 else (second, first)), limit=0, rng=_DeckCasts(FALLING_STARS),
          observer=lambda kind, **d: cast.append(('first' if d['player'] is first else 'second', d['spell']))
          if kind == 'spell' else None)
    return cast


@pytest.mark.parametrize('first_attacker_seat', (0, 1))
@pytest.mark.parametrize('first,second,expected', (
    (([SHRIVEL], []), ([PIGOMORPH], []), [('first', SHRIVEL), ('second', PIGOMORPH)]),
    (([SMITE], [DECK]), ([], []), [('first', SMITE), ('first', FALLING_STARS)]),
    (([SHRIVEL], []), ([PIGOMORPH], [DECK]), [('first', SHRIVEL), ('second', PIGOMORPH), ('second', FALLING_STARS)]),
    (([], [DECK]), ([SMITE], []), [('first', FALLING_STARS), ('second', SMITE)]),
    (([SHRIVEL], [DECK]), ([SMITE], [DECK]),
     [('first', SHRIVEL), ('first', FALLING_STARS), ('second', SMITE), ('second', FALLING_STARS)]),
))
def test_the_first_attacker_casts_all_their_start_spells_first_held_ones_before_the_decks(
        first, second, expected, first_attacker_seat):
    """TO-049: each player casts the spells they hold, then their Deck of Many Things' one; the player who attacks first
    does all of theirs before the other player's."""
    assert _start_spells(first, second, first_attacker_seat) == expected


@pytest.mark.parametrize('deck_attacks_first', (False, True))
def test_falling_stars_hurts_a_pig_only_if_the_pigomorph_was_cast_before_it(deck_attacks_first):
    """The order shows on the board: Falling Stars hurts only the Pigs that are already there."""
    caster = make_player(raw=True, characters=[make_character(attack=1, health=100)], spells=[PIGOMORPH],
                         treasures=[] if deck_attacks_first else [BOOTS])
    other = make_player(raw=True, characters=[make_character(position=2, attack=1, health=100)],
                        treasures=[DECK] + ([BOOTS] if deck_attacks_first else []))
    fight(caster, other, limit=0, rng=_DeckCasts(FALLING_STARS))
    assert other.characters[2].health == (10 if deck_attacks_first else 9)


# --- spells that already acted in the shop ------------------------------------------------------------------------

def test_a_spell_whose_effect_is_permanent_is_not_cast_again_at_the_start_of_the_brawl():
    """Blessing of Athena ("Give your characters +1/+1 permanently") acted when it was cast in the shop: the board the
    fight starts from already has the +1/+1 (a played fight: the board was 11/11 and stayed so), so it isn't cast again."""
    player = make_player(raw=True, characters=[make_character(position=1, attack=11, health=11)],
                         spells=["SBB_SPELL_ANGEL'SBLESSING"])
    enemy = make_player(raw=True, characters=[make_character(attack=0, health=100)])
    fight(player, enemy, limit=0)
    assert (player.characters[1].attack, player.characters[1].health) == (11, 11)


@pytest.mark.parametrize('spell_id', START_OF_FIGHT_SPELLS)
def test_only_the_spells_that_act_in_the_shop_skip_the_start_of_the_brawl(spell_id):
    """Every other start-of-brawl spell (damage, "this brawl", "at the start of the brawl") still acts at the start."""
    player = make_player(spells=[spell_id])
    player.prepare_combat()  # where the spells you start with are registered
    events = [event for event in player._events.get('OnStart', ()) if event.kwargs.get('spell') == spell_id]
    acts_in_the_shop = spell_registry[spell_id].acts_in_the_shop
    assert bool(events) != acts_in_the_shop
    assert acts_in_the_shop == (spell_id in ("SBB_SPELL_ANGEL'SBLESSING", 'SBB_SPELL_RIDEOFTHEVALKYRIES'))


def test_a_random_start_of_brawl_spell_can_still_be_a_blessing():
    """The Deck of Many Things casts a random spell at the start of the brawl: a Blessing cast then does act."""
    from sbbbattlesim.utils import _spell_pool
    assert "SBB_SPELL_ANGEL'SBLESSING" in {cls.id for cls in _spell_pool('start', 6, START_OF_FIGHT_SPELLS)}


# --- buffs to your own characters are already on the board a fight starts from ------------------------------------------

VALKYRIES = 'SBB_SPELL_RIDEOFTHEVALKYRIES'
BLESSING = "SBB_SPELL_ANGEL'SBLESSING"


def _board_after_the_start(spells):
    player = make_player(raw=True, characters=[make_character(position=1, attack=7, health=9),
                                               make_character(position=2, attack=3, health=3)], spells=spells)
    enemy = make_player(raw=True, characters=[make_character(attack=0, health=100)])
    fight(player, enemy, limit=0)
    return [(player.characters[slot].attack, player.characters[slot].health) for slot in (1, 2)]


@pytest.mark.parametrize('spell_id', [VALKYRIES, BLESSING])
def test_a_buff_to_your_characters_held_as_a_spell_is_not_cast_again_at_the_start(spell_id):
    """The board a fight starts from has the effect already, yours or an opponent's: Ride of the Valkyries cast in the
    shop (Player.log 2026-12-16 #6, #26), an opponent's held one (#15, shared-beauty #11: no FX, no +4 at the start),
    Blessing of Athena (two corpus fights)."""
    assert _board_after_the_start([spell_id]) == [(7, 9), (3, 3)]


def test_a_random_cast_of_ride_of_the_valkyries_does_act():
    """The Deck of Many Things casts a random spell at the start of the brawl, Valkyries included (2026-12-11-b)."""
    from sbbbattlesim.utils import _spell_pool
    assert VALKYRIES in {cls.id for cls in _spell_pool('start', 6, START_OF_FIGHT_SPELLS)}


@pytest.mark.parametrize('spell_id', ['SBB_SPELL_FALLINGSTARS', 'SBB_SPELL_EARTHQUAKE'])
def test_a_spell_that_needs_the_enemy_still_acts_at_the_start(spell_id):
    # (Player-prev.log: Earthquake and Pigomorph acted at the start of their fights.)
    player = make_player(raw=True, characters=[make_character(position=1, attack=7, health=9)], spells=[spell_id])
    enemy = make_player(raw=True, characters=[make_character(position=1, attack=0, health=100)])
    fight(player, enemy, limit=0)
    assert enemy.characters[1].health < 100


@pytest.mark.parametrize('boots_on_first_seat', (True, False))
def test_the_first_attackers_dragons_attack_first_each_side_from_the_left(boots_on_first_seat):
    """8 of 8 logged fights with a Dragon on both sides: the player who attacks first has theirs go first; and 45 of 45
    pairs on one side: the lower slot first."""
    boots = ["SBB_TREASURE_HERMES'BOOTS"]
    dragons = lambda: [make_character(id='SBB_CHARACTER_LIGHTNINGDRAGON', position=slot, attack=1, health=500)
                       for slot in (2, 5)]
    seats = [make_player(raw=True, characters=dragons(), treasures=boots if boots_on_first_seat == (seat == 0) else [])
             for seat in (0, 1)]
    first, second = seats if boots_on_first_seat else reversed(seats)
    attacks = []
    fight(*seats, limit=0, observer=lambda kind, **d: attacks.append((d['attacker'].player, d['attacker'].position))
          if kind == 'attack' else None)
    assert attacks == [(first, 2), (first, 5), (second, 2), (second, 5)]
