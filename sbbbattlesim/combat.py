import logging
import sys
import typing
from dataclasses import dataclass
from functools import lru_cache

from sbbbattlesim.action import Action, ActionReason
from sbbbattlesim.events import EventManager, EventStack, dispatch_key
from sbbbattlesim.player import Player
from sbbbattlesim.record import Record
from sbbbattlesim.spells import registry as spell_registry
from sbbbattlesim.stats import calculate_adv_stats, StatBase
from sbbbattlesim.utils import DEFAULT_RNG

sys.setrecursionlimit(500)

logger = logging.getLogger(__name__)

FRONT = (1, 2, 3, 4)
BACK = (5, 6, 7)


@dataclass
class CombatStats:
    win_id: (str, None)
    damage: int
    adv_stats: typing.Dict[str, typing.Dict[str, int]]  # {player.id: {stats_display_name: stats_value}}
    first_attacker: (str, None)


def calculate_damage(player: Player) -> int:
    if player is None:
        return 0

    damage = player.level
    for char in player.valid_characters():
        damage += 3 if char.golden else 1

    return damage


def fight(p1: Player, p2: Player, limit=-1, rng=None, observer=None):
    """
    One fight between two players. `rng` makes every random choice of the fight (anything with random.Random's
    choice and sample); by default the random module's shared generator, so random.seed() still steers it.
    `observer`, if given, is called as observer(kind, **details) as the fight happens, for tools that follow a fight
    step by step (the tracker's fight replay). It only watches: it must not change the fight.
        'attack'    attacker, defender (characters), after both sides' before-attack triggers (so a Medusa's
                    defender is the Statue), as the hits are about to land
        'damage'    source, target, amount (a character losing health; source may be a character, hero, spell or
                    treasure)
        'death'     character
        'summon'    character (already in its slot)
        'transform' old, new (characters)
        'spell'     player, spell (an id), target (a character or None): a spell cast during the fight
    """
    p1.rng = p2.rng = rng if rng is not None else DEFAULT_RNG
    p1.observer = p2.observer = observer
    p1.seat, p2.seat = 0, 1
    p1.prepare_combat()
    p2.prepare_combat()
    p1.opponent, p2.opponent = p2, p1

    attacker, defender = who_goes_first(p1, p2)
    first_attacker = attacker.id

    class FightEventManager(EventManager):
        def get(self, event):
            evts = p1._events.get(event, set()) | p2._events.get(event, set())
            evts_set = set(evts)
            processed_events = set()

            if not evts:
                return

            sorting_lambda = dispatch_key
            evts = sorted(evts, key=sorting_lambda, reverse=True)

            priority = None

            while True:
                if not evts:
                    break

                evt = evts[0]
                evts = evts[1:]

                processed_events.add(evt)

                if priority is None:
                    priority = evt.priority
                elif evt.priority < priority:
                    priority = evt.priority
                elif evt.priority > priority:
                    continue

                yield evt

                new_evts_set = p1._events.get(event, set()) | p2._events.get(event, set())

                if evts_set != new_evts_set:
                    evts_set = set(new_evts_set) - processed_events
                    evts = sorted(evts_set, key=sorting_lambda, reverse=True)

                if not evts:
                    break

        def __call__(self, event, stack=None, *args, **kwargs):
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'{self.pretty_print()} triggered event {event}')

            # If an event stack already exists use it otherwise make a new stack
            stack = stack or EventStack()

            if not p1._events.get(event, set()) | p2._events.get(event, set()):
                return stack

            with stack.open(*args, **kwargs) as executor:
                for evt in self.get(event):
                    if not evt.active():
                        continue
                    if logger.isEnabledFor(logging.DEBUG):
                        logger.debug(f'Firing {evt} with {args} {kwargs}')
                    executor.execute(evt, *args, **kwargs)

            return stack

    fight_event_manager = FightEventManager()

    if logger.isEnabledFor(logging.DEBUG):
        logger.debug('********************SETTING UP COMBAT')
    fight_event_manager('OnSetup')
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug('********************STARTING COMBAT')
    fight_event_manager('OnStart')
    fight_event_manager('OnStartAttack')

    turn = 0

    winner, loser = None, None

    while True:
        if (limit > -1 and turn >= limit) or turn >= 100:
            break

        # Try to figure out if there is a winner
        attacker_no_characters_left = not bool(attacker.valid_characters())
        defender_no_characters_left = not bool(defender.valid_characters())

        if attacker_no_characters_left and defender_no_characters_left:
            break
        elif attacker_no_characters_left:
            winner, loser = defender, attacker
            break
        elif defender_no_characters_left:
            winner, loser = attacker, defender
            break
        elif not (any(char.attack > 0 for char in attacker.valid_characters())
                  or any(char.attack > 0 for char in defender.valid_characters())):
            break

        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'********************NEW ROUND OF COMBAT: turn={turn}')

        if logger.isEnabledFor(logging.INFO):
            logger.info(f'Attacker {attacker.pretty_print()}')
        if logger.isEnabledFor(logging.INFO):
            logger.info(f'Defender {defender.pretty_print()}')

        # Get Attacker
        attack_position = attacker.get_attack_slot()
        if attack_position is not None:
            attack(attacker=attacker, defender=defender, attack_position=attack_position)
        else:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'NO ATTACKER')

        turn += 1
        attacker, defender = defender, attacker

    p1.opponent, p2.opponent = None, None

    adv_stats = {
        p1.id: calculate_adv_stats(p1),
        p2.id: calculate_adv_stats(p2)
    }

    if winner:
        return CombatStats(
            win_id=winner.id,
            damage=calculate_damage(winner),
            adv_stats=adv_stats,
            first_attacker=first_attacker
        )
    else:
        return CombatStats(
            win_id=None,
            damage=0,
            adv_stats=adv_stats,
            first_attacker=first_attacker
        )

def who_goes_first(p1, p2):
    p1cnt = _who_goes_first(p1)
    p2cnt = _who_goes_first(p2)

    if p1cnt > p2cnt:
        attacking, defending = p1, p2
    elif p2cnt > p1cnt:
        defending, attacking = p1, p2
    else:
        attacking, defending = p1.rng.sample((p1, p2), 2)

    return attacking, defending


def _who_goes_first(player):
    """How many "you attack first" effects the player has; the player with more attacks first, a tie is random.

    The sources are the hero (Sad Dracula), spells (Hermes' Magic Beans, cast in the shop) and treasures (Hermes'
    Boots), each declaring `attacks_first`. A treasure counts `times()` (Mimic/Collector double it). Two copies of the
    same card count once (HYPOTHESIS: no fight has had two Boots or two Beans, and the effect may well stack).
    """
    count = int(player.hero.attacks_first)
    count += sum(1 for spell_id in set(player.spells) if spell_registry[spell_id].attacks_first)
    count += sum(times for times in {t.id: t.times() for t in player.treasures if t.attacks_first}.values())
    return count


def _slay(attack_character, killed_character, early, **kwargs):
    """attack_character's slay events (OnAttackAndKill) for killing killed_character: the ones that come before the
    dead leave the board (`before_deaths`: Trophy Hunter's), or the others."""
    events = [event for event in attack_character._events.get('OnAttackAndKill', ())
              if getattr(event, 'before_deaths', False) == early]
    if not events:
        return
    kwargs = dict(reason=ActionReason.SLAY, killed_character=killed_character) | kwargs
    with EventStack().open(**kwargs) as executor:
        for event in sorted(events, key=dispatch_key, reverse=True):
            if event not in attack_character._events.get('OnAttackAndKill', ()) or not event.active():
                continue
            executor.execute(event, **kwargs)
            if event.recorded:
                attack_character.player.combat_records.append(Record(event=event))


def attack(attack_position, attacker, defender, **kwargs):
    attack_character = attacker.characters.get(attack_position)
    if attack_character is None:
        return

    front_characters = defender.valid_characters(_lambda=lambda char: char.position in FRONT and char is not attack_character)
    back_characters = defender.valid_characters(_lambda=lambda char: char.position in BACK and char is not attack_character)
    # Fliers target back first everyone else targets front first
    if attacker.characters.get(attack_position).flying:
        if any(back_characters):
            valid_defenders = back_characters
        else:
            valid_defenders = front_characters
    else:
        if any(front_characters):
            valid_defenders = front_characters
        else:
            valid_defenders = back_characters

    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(f'VALID DEFENDERS ({[valid.pretty_print() for valid in valid_defenders]})')

    if not valid_defenders:
        return

    defend_character = attacker.rng.choice(valid_defenders)
    defend_position = defend_character.position

    # AFTER THIS POINT BOTH ATTACK AND DEFEND POSITION IS DEFINED
    # The characters in attack and defend slots may change after this point so
    # before each event attack_character and defend character is set again
    if logger.isEnabledFor(logging.INFO):
        logger.info(f'{attack_character.pretty_print()} -> {defend_character.pretty_print()}')

    # Pre Damage Event
    # These functions can change the characters in given positions like Medusa
    attacker.characters.get(attack_position)('OnPreAttack', attack_position=attack_position, defend_position=defend_position, defend_player=defender, reason=ActionReason.PRE_ATTACK, **kwargs)
    defender.characters.get(defend_position)('OnPreDefend', attack_position=attack_position, defend_position=defend_position, attack_player=attacker, reason=ActionReason.PRE_DEFEND, **kwargs)

    # We are pulling the latest attack_character and defend character incase they changed
    attack_character = attacker.characters.get(attack_position)
    defend_character = defender.characters.get(defend_position)

    if attack_character is None or defend_character is None:
        return

    if attacker.observer is not None:
        attacker.observer('attack', attacker=attack_character, defender=defend_character)

    attacker_damage = defend_character.generate_attack(target=attack_character, source=defend_character, reason=ActionReason.DAMAGE_WHILE_DEFENDING, attacking=False)
    defender_damage = attack_character.generate_attack(target=defend_character, source=attack_character, reason=ActionReason.DAMAGE_WHILE_ATTACKING, attacking=True)

    hits = [defender_damage] if attack_character.ranged else [attacker_damage, defender_damage]
    for hit in hits:
        hit.execute()
    Action.hold_deaths(*hits)
    previous_attacked, defender.attacked_character = defender.attacked_character, defend_character

    # SLAY: a slay plays once the dead have left the board, before the effects of their deaths: the log shows the
    # slay first, and a Southern Siren that died slaying summoned its copy into its own slot. A Trophy Hunter's Last
    # Breath slays come before that, while the dead still hold their slots: a Princess Peep that died slaying put her
    # slay Sheep around her own slot, and then her Last Breath's Sheep into it.
    killed = [char for char in defender_damage.targets if char.dead]
    for char in killed:
        _slay(attack_character, char, early=True, **kwargs)

    def slay_and_post_attack():
        for char in killed:
            _slay(attack_character, char, early=False, **kwargs)
        # for copycat to work properly
        attack_character('OnPostAttack', attack_position=attack_position, defend_position=defend_position,
                         reason=ActionReason.POST_ATTACK, **kwargs)

    # Both fighters die together (action.die_together)
    Action.resolve_together(*hits, after_leaving=slay_and_post_attack)

    # for cupid to work properly
    defend_character('OnPostDefend', attack_position=attack_position, defend_position=defend_position, reason=ActionReason.POST_DEFEND, **kwargs)

    defender.attacked_character = previous_attacked

    # Bonus attacks (Court Wizard) happen once everything this attack set off has played out
    # (from the slot the character holds now: it may have been brought back into another one since it was queued)
    while defender.bonus_attacks:
        bonus_character = defender.bonus_attacks.pop(0)
        if defender.is_on_board(bonus_character):
            attack(attack_position=bonus_character.position, attacker=defender, defender=attacker)
