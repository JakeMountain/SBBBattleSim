import logging
import sys
import typing
from dataclasses import dataclass
from functools import lru_cache

from sbbbattlesim.action import Action, ActionReason
from sbbbattlesim import events as event_module
from sbbbattlesim.events import EventManager, EventStack, OnSlay, dispatch_key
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
        'attack'    attacker, defender (characters), after everything that plays before the blows (TO-039: the
                    attacker's side's triggers, the defender's, then Medusa's transform, so a Medusa's defender is the
                    Statue), as the hits are about to land
        'damage'    source, target, amount (a character losing health; source may be a character, hero, spell or
                    treasure)
        'death'     character
        'summon'    character (already in its slot)
        'transform' old, new (characters)
        'spell'     player, spell (an id), target (a character or None): a spell cast during the fight
        'trigger'   source (the character, hero, treasure or spell whose ability it is), event (the kind: OnDeath,
                    OnLastBreath for a Last Breath, OnSlay, ...): an ability fires. Everything until its 'trigger_end' (source) is its
                    doing, abilities it sets off included (each with its own 'trigger'). Many do nothing at all.
    """
    if observer is None:
        return _fight(p1, p2, limit, rng, observer)
    event_module.watched += 1
    try:
        return _fight(p1, p2, limit, rng, observer)
    finally:
        event_module.watched -= 1


def _fight(p1, p2, limit, rng, observer):
    p1.rng = p2.rng = rng if rng is not None else DEFAULT_RNG
    p1.observer = p2.observer = observer
    p1.seat, p2.seat = 0, 1
    attacker, defender = who_goes_first(p1, p2)
    first_attacker = attacker.id
    # In this order: the first attacker casts all of their start-of-brawl spells before the other player's (TO-049)
    attacker.prepare_combat()
    defender.prepare_combat()
    p1.opponent, p2.opponent = p2, p1

    class FightEventManager(EventManager):
        def registered(self, event):
            return p1._events.get(event, set()) | p2._events.get(event, set())

        def record(self, evt):
            pass  # (the players' own managers record: a fight-wide event has no player to record for)

    fight_event_manager = FightEventManager()

    if logger.isEnabledFor(logging.DEBUG):
        logger.debug('********************SETTING UP COMBAT')
    fight_event_manager('OnSetup')
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug('********************STARTING COMBAT')
    fight_event_manager('OnStart')
    # The Lightning Dragons' bonus attacks: the first attacker's, left to right, then the other player's (TO-030)
    attacker('OnStartAttack')
    defender('OnStartAttack')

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


def _slay(attack_character, killed_character, **kwargs):
    """attack_character's slay events (OnAttackAndKill) for killing killed_character, in the order of their priority."""
    events = list(attack_character._events.get('OnAttackAndKill', ()))
    if not events:
        return
    kwargs = dict(reason=ActionReason.SLAY, killed_character=killed_character) | kwargs
    stack = EventStack()
    for event in sorted(events, key=dispatch_key, reverse=True):
        if event not in attack_character._events.get('OnAttackAndKill', ()):
            continue
        # Each slay ability plays with what it sets off: the watchers of the slay and the extra triggers Baba Yaga
        # gives it (OnSlay) come right after it, before the next ability (Empress Pea: five triggers of each of her
        # Riverwish Mermaids, then those of her Last Breath slay; Player.log 2026-12-16 fights 14 and 15).
        with stack.open(**kwargs) as executor:
            executor.execute(event, **kwargs)
            if event.slay:
                _watchers_see_the_slay(attack_character)
        if event.recorded:
            attack_character.player.combat_records.append(Record(event=event))


def _watchers_see_the_slay(slayer):
    """
    The slay watchers of the slayer's side ("when another one of your characters triggers a Slay": Jormungand, Shadow
    Assassin; Bad Moon) see the slay as it plays, the ones its own ability has just brought in included, though a
    dead slayer has left the board (TO-041) and so is out of reach of the auras that bring them. A golden Southern
    Siren that died slaying a golden Jormungand summoned two copies of it, and each got +40/+40 for her slay (Player.log
    2026-12-11 fight 17). So a slayer off the board is given the watching auras of its side it doesn't have yet, before
    its slay is announced (the executor's exit). A slayer on the board gets them as they arrive, like any character.
    """
    if slayer.player.is_on_board(slayer):
        return
    for aura in sorted(slayer.player.auras, key=lambda aura: (aura.priority, -aura.seq), reverse=True):
        if aura.event is not None and issubclass(aura.event, OnSlay) and slayer not in aura._char_buffer:
            aura.execute(slayer)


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

    # Before the blows (TO-039), in this order: the attacker's side's "when it attacks" triggers (Oni Tyrant, Spear of
    # Achilles: their bonus is on the attacker before anything else), the defender's "when I'm attacked" (Rotten
    # Appletree lowers the attacker to 1 Health), then what the attacker does to its target (Medusa's Statue). Each
    # step may change who stands in either slot, so both are read again before each one, and the attack is off if
    # either slot is empty.
    pre_strike = (
        (attacker, attack_position, 'OnPreAttack', dict(defend_player=defender, reason=ActionReason.PRE_ATTACK)),
        (defender, defend_position, 'OnPreDefend', dict(attack_player=attacker, reason=ActionReason.PRE_DEFEND)),
        (attacker, attack_position, 'OnPreStrike', dict(defend_player=defender, reason=ActionReason.PRE_ATTACK)),
    )
    for player, position, event, event_kwargs in pre_strike:
        attack_character = attacker.characters.get(attack_position)
        defend_character = defender.characters.get(defend_position)
        if attack_character is None or defend_character is None:
            return
        player.characters.get(position)(event, attack_position=attack_position, defend_position=defend_position,
                                        **event_kwargs, **kwargs)

    # We are pulling the latest attack_character and defend character incase they changed
    attack_character = attacker.characters.get(attack_position)
    defend_character = defender.characters.get(defend_position)

    if attack_character is None or defend_character is None:
        return

    if attacker.observer is not None:
        attacker.observer('attack', attacker=attack_character, defender=defend_character)

    attacker_damage = defend_character.generate_attack(target=attack_character, source=defend_character, reason=ActionReason.DAMAGE_WHILE_DEFENDING, attacking=False)
    defender_damage = attack_character.generate_attack(target=defend_character, source=attack_character, reason=ActionReason.DAMAGE_WHILE_ATTACKING, attacking=True)

    # The bonus attacks this attack sets off (Court Wizard) are its own: they play once it has played out, each with
    # what it sets off in turn, before the bonus attacks that an attack higher up is still waiting to make.
    outer_bonus_attacks, defender.bonus_attacks = defender.bonus_attacks, []

    hits = [defender_damage] if attack_character.ranged else [attacker_damage, defender_damage]
    for hit in hits:
        hit.execute()
    Action.hold_deaths(*hits)
    # Everything the attack damages was attacked: Doombreath's also hits the characters behind its target.
    previous_attacked, defender.attacked_characters = defender.attacked_characters, set(defender_damage.targets)

    # SLAY: a slay plays once the dead have left the board, before the effects of their deaths (action.die_together
    # says who leaves when): the log shows the slay first, and a Southern Siren that died slaying summoned its copy
    # into its own slot.
    killed = [char for char in defender_damage.targets if char.dead]

    def slay():
        for char in killed:
            _slay(attack_character, char, **kwargs)

    slay.slayers = (attack_character,)

    # "After I attack" (Copycat): once the attacker's own death, if it died, has played out, before what its target's
    # death sets off (TO-044).
    def post_attack():
        attack_character('OnPostAttack', attack_position=attack_position, defend_position=defend_position,
                         reason=ActionReason.POST_ATTACK, **kwargs)

    has_post_attack = bool(attack_character._events.get('OnPostAttack'))
    # Both fighters die together (action.die_together)
    Action.resolve_together(*hits, after_leaving=slay, attacker=attack_character.player,
                            after_death_of=(attack_character, post_attack) if has_post_attack else None)

    # for cupid to work properly
    defend_character('OnPostDefend', attack_position=attack_position, defend_position=defend_position, reason=ActionReason.POST_DEFEND, **kwargs)

    defender.attacked_characters = previous_attacked

    # Bonus attacks (Court Wizard) happen once everything this attack set off has played out
    # (from the slot the character holds now: it may have been brought back into another one since it was queued).
    # A bonus attack, like any attack, goes at the bonus attacker's enemy: not back at whoever made this attack, which
    # is the Wizard's own side when Cupid turns a character on its own side (TO-004).
    bonus_attacks, defender.bonus_attacks = defender.bonus_attacks, outer_bonus_attacks
    for bonus_character in bonus_attacks:
        if defender.is_on_board(bonus_character):
            attack(attack_position=bonus_character.position, attacker=defender, defender=defender.opponent)
