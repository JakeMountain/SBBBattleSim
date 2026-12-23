import concurrent.futures
import hashlib
import logging
import time
from copy import deepcopy
from dataclasses import dataclass
from typing import Dict, List
import json

from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.combat import CombatStats, fight
from sbbbattlesim.player import Player
from sbbbattlesim.stats import finalize_adv_stats

logger = logging.getLogger(__name__)


def _tribes(data, content_id: str) -> list:
    """A card's tribes: the log's subtypes, or, when it gives none (None, as against an empty list for a card with
    no tribe), the tribes of the card itself."""
    if data.subtypes is not None:
        return [subtype.lower() for subtype in data.subtypes]
    return [tribe.value for tribe in character_registry[content_id]._tribes]


def from_state(state: dict):
    sim_data = {}
    for player, player_data in state.items():

        characters = []
        treasures = []
        hero = None
        spells = []
        level = 0
        hand = []
        mirhi_counter = 0
        knocked_out = False
        health = ''

        for data in player_data:
            if data.zone == 'Char':
                content_id = data.content_id.replace('GOLDEN_', '')

                characters.append({
                    'id': content_id,
                    'attack': int(data.cardattack),
                    'health': int(data.cardhealth),
                    'golden': data.is_golden if isinstance(data.is_golden, bool) else data.is_golden.lower() == "true",
                    'cost': int(data.cost),
                    'position': int(data.slot) + 1,  # This is done to match slot to normal board positions
                    'tribes': _tribes(data, content_id),
                    'quest_counter': int(data.counter) if data.counter else 0
                })
            elif data.zone == 'Treasure':
                treasures.append(data.content_id)
            elif data.zone == 'Hero':
                hero = data.content_id
                mirhi_counter = data.counter
                level = int(data.level) if hasattr(data, "level") else 0
                # the hero's health is the player's: 0 or less, and this board is a knocked-out player's ghost
                health = str(getattr(data, 'cardhealth', '')).strip()
                knocked_out = health.lstrip('-').isdigit() and int(health) <= 0
            elif data.zone == 'Spell':
                spells.append(data.content_id)
            elif data.zone == 'Hand':
                content_id = data.content_id.replace('GOLDEN_', '')
                hand.append({
                    'id': content_id,
                    'attack': int(data.cardattack) if data.cardattack else 0,
                    'health': int(data.cardhealth) if data.cardhealth else 0,
                    'golden': data.is_golden if isinstance(data.is_golden, bool) else data.is_golden.lower() == "true",
                    'cost': int(data.cost),
                    'position': int(data.slot) + 1,  # This is done to match slot to normal board positions
                    'tribes': _tribes(data, content_id),
                    'quest_counter': int(data.counter) if data.counter else 0
                })
            elif data.zone == 'NONE' and '_SPELL_' in data.content_id:
                spells.append(data.content_id)

        sim_data[player] = {
            **({'health': int(health)} if hero is not None and health.lstrip('-').isdigit() else {}),
            'characters': characters,
            'treasures': treasures,
            'hero': hero,
            'spells': spells,
            'level': level,
            'hand': hand
        }
        if hero == "SBB_HERO_KINGLION":
            sim_data[player]['mihri_buff'] = int(mirhi_counter)
        if knocked_out:
            sim_data[player]['knocked_out'] = True

    assert isinstance(sim_data, dict)

    if logger.isEnabledFor(logging.INFO):
        logger.info(json.dumps(sim_data))

    return sim_data


def own_stats(board: dict, zone: str, index: int) -> dict:
    """
    {'attack', 'health', 'tribes'} that a character shown in the shop has by itself: what its side's board shows of
    it, less what that board lends it (auras, Supports, a Scion of the Storm's or Crafty's own aura). `board` is one
    player's side in the simulator's input format, as it stood when the character was shown so; the character is
    `board[zone][index]`, `zone` being 'characters' or 'hand'. What a Captain Croc is given as `swallowed` is this,
    worked out from the board the character was swallowed from: by the fight, that board is gone.
    """
    # (Nothing here asks what the side's own Crocs hold, and a board with one that isn't known couldn't be built.)
    board = {**board, 'characters': [dict(char) for char in board.get('characters', ())],
             'hand': [dict(char) for char in board.get('hand', ())]}
    for char in board['characters'] + board['hand']:
        char.setdefault('swallowed', [])
    player = Player(id='', **board)
    if zone == 'hand':
        char = player.hand[index]  # (Player has taken off what the board lends a hand card: work_out_own_stats)
        attack, health, tribes = char._base_attack, char._base_health, char.tribes
    else:
        attack, health, tribes = player.characters[board['characters'][index]['position']].own_stats()
    return {'attack': max(attack, 0), 'health': max(health, 1), 'tribes': sorted(tribe.value for tribe in tribes)}


def _fresh_copy(data):
    """A copy of the input (plain dicts, lists and values) for one fight. deepcopy did the same, more slowly."""
    if isinstance(data, dict):
        return {key: _fresh_copy(value) for key, value in data.items()}
    if isinstance(data, list):
        return [_fresh_copy(value) for value in data]
    return data


def simulate_brawl(data: dict, k: int) -> List[CombatStats]:
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(f'Simulation Process Starting (k={k})')
    return [fight(*(Player(id=i, **d) for i, d in _fresh_copy(data).items())) for _ in range(k)]


def _process(data: dict, t: int = 1, k: int = 1, timeout: int = 30) -> List[CombatStats]:
    raw = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=t) as executor:
        futures = [executor.submit(simulate_brawl, data, k) for _ in range(t)]
        for future in concurrent.futures.as_completed(futures, timeout=timeout):
            raw.extend(future.result())

    return raw


@dataclass
class SimulationStats:
    _id: hash
    run_time: float
    # starting_board: Board
    results: List[CombatStats]
    adv_stats: Dict[str, Dict[str, str]]  # {player_id: {stat_name: stat_value}
    raw: dict


def simulate(state: dict, t: int = 1, k: int = 1, timeout: int = 30) -> SimulationStats:
    data = from_state(state)
    start = time.perf_counter()
    results = _process(data, t, k, timeout)
    return SimulationStats(
        _id=hashlib.sha256(str(data).encode('utf-8')),
        run_time=time.perf_counter() - start,
        results=results,
        adv_stats=finalize_adv_stats(results),
        raw=data
    )
