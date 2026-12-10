"""
The simulator's cards against the game's card data (the tracker's assets/CardFile.txt): tribes, level/cost and base
stats of every character (regular and golden), the level of every treasure and spell, and which characters random
summons can pick. Card data is the evidence for these numbers, so a mismatch is a simulator bug unless the card is
listed in EXCLUDED* below with its reason.

CardFile.txt belongs to the tracker. Point SBB_CARDFILE at it, or run from a checkout that has it at
<sim>/../../assets (the tracker's submodule layout) or <sim>/../../repo/assets (a worktree beside the tracker repo).
The tests that need it skip when it can't be found; the id-typo test doesn't need it.
"""
import os
import re
from pathlib import Path

import pytest

from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.heroes import registry as hero_registry
from sbbbattlesim.player import Player
from sbbbattlesim.spells import registry as spell_registry
from sbbbattlesim.treasures import registry as treasure_registry
from sbbbattlesim.utils import Tribe

SIM_ROOT = Path(__file__).resolve().parent.parent

# Characters the card data doesn't describe (so nothing to compare), each with its reason.
EXCLUDED = {
    'SBB_CHARACTER_CERBERUS': 'deactivated placeholder with Broc Lee stats, not in the card data',
    'SBB_CHARACTER_RAZORLEAFOAK': 'deactivated (Broc Lee, a card since removed from the game), kept for old logs',
    'SBB_CHARACTER_UNASSUMINGSHEEP': "Sheep in Wolf's Clothing, gone from the card data, kept for old logs and simcheck boards",
    'SPAWN_TEST': 'a fixture tests/__init__.py registers, not a card',
}
# Treasures and spells the registry has and the card data no longer does (removed cards kept for old logs).
EXCLUDED_ITEMS = {
    'SBB_TREASURE_BOOKOFHEROES': 'gone from the card data',
    'SBB_TREASURE_CIRCLEOFLIFE': 'gone from the card data',
    'SBB_TREASURE_DWARVENFORGE': 'gone from the card data',
    'SBB_TREASURE_EXPLODINGMITTENS': 'gone from the card data',
    'SBB_TREASURE_JUMPINGJACKS': 'gone from the card data',
    'SBB_TREASURE_THEARK': 'gone from the card data',
    'SBB_SPELL_BEASTWITHIN': 'gone from the card data',
}


def _find_card_file():
    candidates = [os.environ.get('SBB_CARDFILE')]
    for parent in (SIM_ROOT.parent.parent, SIM_ROOT.parent.parent.parent):
        candidates += [parent / 'assets' / 'CardFile.txt', parent / 'repo' / 'assets' / 'CardFile.txt']
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return None


def _load():
    path = _find_card_file()
    if path is None:
        return {}
    rows = {}
    for line in path.read_text(encoding='utf-8').splitlines()[1:]:
        fields = line.split('|')
        if len(fields) < 12:
            continue
        is_character = fields[10] == 'Character'
        rows[fields[1]] = dict(
            name=fields[3], in_pool=fields[2] == 'True', cost=int(fields[4]), level=int(fields[5]),
            attack=int(fields[6] or 0), health=int(fields[7] or 0), type=fields[10],
            tribes={Tribe(t.strip().lower()) for t in fields[11].split(' - ') if t.strip()} if is_character else set(),
        )
    return rows


CARDS = _load()
needs_card_file = pytest.mark.skipif(not CARDS, reason='CardFile.txt not found (set SBB_CARDFILE)')

CHARACTER_IDS = [id_ for id_ in character_registry.characters if id_ not in EXCLUDED]


@needs_card_file
@pytest.mark.parametrize('char_id', CHARACTER_IDS)
def test_character_matches_card_data(char_id):
    cls = character_registry[char_id]
    card = CARDS.get(char_id)
    assert card is not None, f'{char_id} is not in CardFile.txt: fix the id, or list it in EXCLUDED with the reason'
    assert card['type'] == 'Character'
    assert set(cls._tribes) == card['tribes'], 'tribes'
    assert cls._level == card['level'], 'level'
    assert cls._level == card['cost'], 'cost (a character the sim builds gets its level as its cost)'
    assert (cls._attack, cls._health) == (card['attack'], card['health']), 'regular stats'


@needs_card_file
@pytest.mark.parametrize(
    'char_id', [id_ for id_ in CHARACTER_IDS if f'GOLDEN_{id_}' in CARDS and id_ != 'SBB_CHARACTER_CAPTAINCROC'])
def test_golden_character_matches_card_data(char_id):
    card = CARDS[f'GOLDEN_{char_id}']
    golden = character_registry[char_id].new(player=Player(id='card data', hero=''), position=1, golden=True)
    assert golden.golden
    assert (golden._base_attack, golden._base_health) == (card['attack'], card['health'])
    assert golden.cost == card['cost']
    assert golden.tribes == card['tribes']


@needs_card_file
@pytest.mark.parametrize('registry', (treasure_registry.treasures, spell_registry.spells), ids=('treasures', 'spells'))
def test_treasure_and_spell_levels_match_card_data(registry):
    wrong = {}
    for id_, cls in registry.items():
        if id_ in EXCLUDED_ITEMS:
            continue
        card = CARDS.get(id_)
        if card is None:
            wrong[id_] = 'not in CardFile.txt'
        elif cls._level != card['level']:
            wrong[id_] = f'sim level {cls._level}, card data {card["level"]}'
    assert wrong == {}


@needs_card_file
def test_spell_costs_match_card_data():
    wrong = {id_: (cls.cost, CARDS[id_]['cost']) for id_, cls in spell_registry.spells.items()
             if id_ not in EXCLUDED_ITEMS and hasattr(cls, 'cost') and cls.cost != CARDS[id_]['cost']}
    assert wrong == {}


@needs_card_file
def test_every_hero_is_in_card_data():
    assert [id_ for id_ in hero_registry.heroes if id_ not in CARDS] == []


@needs_card_file
def test_random_summons_pick_from_the_characters_the_card_data_puts_in_the_pool():
    """Registry.filter backs every "summon a random character" (Pumpkin King, Trojan Donkey, Polywoggle...)."""
    in_pool = {char.id for char in character_registry.filter()}
    expected = {id_ for id_ in CHARACTER_IDS if CARDS[id_]['in_pool'] and CARDS[id_]['level'] > 1}
    assert in_pool - set(EXCLUDED) == expected


def test_every_card_id_the_simulator_names_is_registered():
    """
    The registries answer an unknown id with the base class, because the tracker feeds in cards the simulator
    doesn't know. That makes a typo'd id in the simulator's own code (a summon, a spell list) fail silently, so
    instead check the source: every character/treasure/spell/hero id it spells out must be registered.
    """
    known = (set(character_registry.characters) | set(treasure_registry.treasures)
             | set(spell_registry.spells) | set(hero_registry.heroes))
    id_pattern = re.compile(r"\b(?:SBB|SPK)_(?:CHARACTER|TREASURE|SPELL|HERO)_[A-Z0-9_'-]*[A-Z0-9_]")
    unknown = {}
    for path in (SIM_ROOT / 'sbbbattlesim').rglob('*.py'):
        for found in id_pattern.findall(path.read_text(encoding='utf-8')):
            if found not in known:
                unknown.setdefault(found, path.name)
    assert unknown == {}
