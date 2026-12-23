import collections
import functools
import inspect
import itertools
import logging
import queue
import typing
from dataclasses import dataclass, field
from typing import List
import copy

from sbbbattlesim.record import Record
from sbbbattlesim.start_of_brawl import RANDOM_ORDER

logger = logging.getLogger(__name__)


# Creation order: breaks ties between events (and actions) of the same priority and position. Sets held them, and
# a set's order follows memory addresses, so the same fight with the same random seed could end differently.
creation_order = itertools.count()


def dispatch_key(event):
    """Higher priority first, then the higher position, then the one created first (sorted with reverse=True)."""
    return event.priority, getattr(event.manager, 'position', 0), -event.seq


# How many fights are being watched right now (combat.fight with an observer). Only then does firing an event look
# for an observer to tell (EventExecutor.execute), so the fights nobody watches (every odds calculation) pay nothing.
watched = 0


def observer_of(event):
    """The observer of the fight an event belongs to, or None: its manager is a player, or a character of one."""
    manager = event.manager
    observer = getattr(manager, 'observer', None)
    if observer is None:
        observer = getattr(getattr(manager, 'player', None), 'observer', None)
    return observer


class OncePerBrawl:
    """
    For a hero or treasure whose effect happens once a brawl ("the first time one of your characters dies each
    brawl": Mordred, Charon, Coin of Charon; Muerte's first Last Breath; the Reduplicator's first summon; the Phoenix
    Feather). `claim_once()` is True the first time it's called and False after, so call it when the effect really
    happens: a trigger that found nothing to do (a character too low a level for Charon, a full board for the
    Reduplicator) leaves it for the next one, while Mordred's first death uses it up even with an empty hand, and so
    does the Feather's first highest-Attack death when that character can't come back (Humpty Dumpty).
    """
    triggered = False

    def claim_once(self) -> bool:
        if self.triggered:
            return False
        self.triggered = True
        return True


class Event:
    # Whether firing it adds a Record to the player's combat_records. Only the stats read these, and only for a few
    # kinds of event (the ones that set this), so the others don't make one.
    recorded = False
    # Whether it stays with its character through a transform (Player.transform). An ability belongs to the card and is
    # gone with it; an effect that watches one of the player's starting characters (Mirror Mirror) is not the
    # character's own, and what the character is turned into is still that starting character.
    kept_through_transform = False

    def __init__(
            self,
            manager: ('EventManager', 'Character', 'Player', 'Board'),
            source: ('Character', 'Hero', 'Spell', 'Treasure'),
            priority: int = 0,
            board_only: bool = None,
            **kwargs
    ):
        self.manager = manager
        self.source = source
        self.priority = priority
        self.kwargs = kwargs
        self.seq = next(creation_order)
        # An ability a character puts on its player (Bearstine doubling summons, Aon buffing mages, ...) works only
        # while that character is on the board: not once it died or was transformed, not while it waits in the hand,
        # and not when its summon found no room. `board_only` says so at registration, and has to be given for those
        # (Romeo's Last Breath registers one for Juliet that must outlive Romeo: board_only=False). Everything else
        # (a character's own events, treasures, heroes, spells) has no such condition.
        if board_only is None:
            if getattr(manager, 'player', None) is manager and hasattr(source, 'position') and hasattr(source, 'player'):
                raise ValueError(f'{source} registers {self.__class__.__name__} on its player: say board_only=True/False')
            board_only = False
        self.board_only = board_only

    def active(self):
        """Whether the ability can fire now: always, unless it is board_only and its source has left the board."""
        return not self.board_only or self.source.player.is_on_board(self.source)

    def __ge__(self, other):
        return self.priority >= other.priority

    def __lt__(self, other):
        return not self.__ge__(other)

    def __le__(self, other):
        return self.priority <= other.priority

    def __gt__(self, other):
        return not self.__le__(other)

    @classmethod
    def is_valid(cls):
        return True

    def __call__(self, *args, **kwargs):
        # TODO Add more logging???
        return self.handle(*args, **kwargs)

    def handle(self, stack, reason=None, *args, **kwargs):
        raise NotImplementedError


class OnSetup(Event):
    '''On Setup of Brawl'''


class OnStart(Event):
    '''Start of Brawl'''


class OnStartAttack(Event):
    '''A bonus attack at the start of brawl (Lightning Dragon). It plays after every OnStart effect, not at a priority
    among them: the logged fights show it after spells, treasures and Robin Wood alike (start_of_brawl.py).'''


class OnSpawn(Event):
    '''Triggered after a unit spawns'''


class OnDespawn(Event):
    '''Triggered after a unit despawns'''


class OnSummon(Event):
    '''A unit is summoned'''

    def __call__(self, *args, **kwargs):
        # A character that comes back (Phoenix Feather) is not a new card: its own "when I'm summoned" effects don't
        # run again (Shoulder Faeries came back with the stats it died with). Everyone else reacts as to any summon.
        returned = kwargs.pop('returned_characters', ())
        if self.source in returned:
            return None
        return super().__call__(*args, **kwargs)

    def handle(self, summoned_characters, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnDeath(Event):
    '''A character dies'''
    last_breath: typing.ClassVar[bool] = False
    # A Last Breath that puts characters on the board (Black Cat's Cat, Baby Bear's Papa Bear, Wombats in Disguise).
    # The order of a death step (TO-022 in combat-trigger-order.md, action.die_together): the Last Breaths that summon,
    # then the hand summons the deaths set off (Time Flies), then every other Last Breath, on both sides. So a
    # summoning Last Breath takes the dead character's slot first, and the other Last Breaths (Good Boy's buff,
    # Wretched Mummy's damage) can reach the card that came out of the hand.
    summons: typing.ClassVar[bool] = False
    # Where a summoning Last Breath plays among the other summoning ones of its death step: higher plays later, on
    # either side. Three Big Pigs' plays after every other summoning Last Breath (TO-040): its Pigs came after the
    # Mama Bear of a Papa Bear and the swallowed character of a Captain Croc that died with it, on its own side and
    # the other's, though by slot it would have gone first.
    summon_rank: typing.ClassVar[int] = 0
    # A trigger on a death that brings a card out of the hand (Time Flies, Mordred), and whether it arrives before
    # the Last Breaths that don't summon (Time Flies: seen in played fights; Mordred: hypothesis, so it doesn't).
    summons_from_hand: typing.ClassVar[bool] = False
    arrives_before_other_last_breaths: typing.ClassVar[bool] = False

    def hand_summon_pending(self) -> bool:
        """Whether this death will bring a card out of the hand (for summons_from_hand triggers)."""
        return False

    @classmethod
    def is_valid(cls):
        return cls.last_breath is True or cls.last_breath is False

    def __call__(self, *args, **kwargs):
        response = self.handle(*args, **kwargs)

        if self.last_breath and not response:
            return 'OnLastBreath', [], {}

        return response

    def handle(self, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnLastBreath(Event):
    '''A character last a last breath'''
    def handle(self, source, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnPreAttack(Event):
    '''An attacking character attacks: its side's "when it attacks" triggers, first before the blows (TO-039)'''
    def handle(self, attack_position, defend_position, defend_player, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnPostAttack(Event):
    '''An attacking character attacks'''
    def handle(self, attack_position, defend_position, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnPreDefend(Event):
    '''A defending character is attacked: after the attacker's OnPreAttack, before its OnPreStrike (TO-039)'''
    def handle(self, attack_position, defend_position, defender, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnPreStrike(Event):
    '''
    An attacker is about to strike its target: after the attacker's side's "when it attacks" triggers (OnPreAttack:
    Oni Tyrant, Spear of Achilles, The White Stag) and the defender's "when I'm attacked" (OnPreDefend: Rotten
    Appletree), just before the blows. Medusa turns her target into a Statue here, so an Appletree she attacks still
    lowers her to 1 Health first (combat-trigger-order.md TO-039).
    '''
    def handle(self, attack_position, defend_position, defend_player, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnPostDefend(Event):
    '''A defending character is attacked'''
    def handle(self, attack_position, defend_position, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnDamagedAndSurvived(Event):
    '''A character gets damaged and doesn't die'''


class OnAttackAndKill(Event):
    '''A character attacks something and kills it'''
    slay: typing.ClassVar[bool] = False

    @classmethod
    def is_valid(cls):
        return cls.slay is True or cls.slay is False

    def __call__(self, *args, **kwargs):
        response = self.handle(*args, **kwargs)

        if self.slay and not response:
            return 'OnSlay', [], {}

        return response

    def handle(self, killed_character, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnSlay(Event):
    '''A character has triggered a slay'''
    def handle(self, source, stack, reason, *args, **kwargs):
        raise NotImplementedError


class OnSpellCast(Event):
    '''A player cast a spell'''
    def handle(self, caster, spell, target, stack, reason=None, *args, **kwargs):
        raise NotImplementedError


class OnBuff(Event):
    '''
    Triggered when something has a stat change: a buff, a debuff, or an aura or support taking its stats back.
    `attack` and `health` are the change, and negative for a loss. `takes_back` (passed when true) marks a change that
    undoes an earlier one: a bonus ending, which `bonuses` tells apart from a debuff.
    '''
    def handle(self, stack, attack, health, reason=None, *args, **kwargs):
        raise NotImplementedError

    @staticmethod
    def bonuses(attack, health, takes_back=False):
        '''
        The part of a change that is a bonus, or a bonus ending: (attack, health), each 0 where it is neither.

        What the game calls a bonus, for the cards that react to one ("Double bonuses to my Attack and Health": Dubly;
        "Bonuses to my Attack also add to my Health": Burn Beard; Echowood's copies):
        - a gain is a bonus, whatever gives it and however long it lasts: a Support, an aura, "this brawl" (Angry's
          +2/+2 made a Triply +6/+6) or "permanently";
        - a bonus ending (a loss that `takes_back` one given earlier: a supporter leaves, an aura's giver dies) takes
          back what the bonus gave, the doubled share too: a Triply lost 48 = 3 x 16 when Pigomorph took away the Fanny
          supporting it (Player.log 2026-12-09 fight 32), and a Burn Beard went from 32/50 to 28/46 when the Sporko
          supporting it died (+4 Attack Support; a shared game's log, round 13);
        - a debuff is not a bonus (a loss from an effect: Robin Wood's -7, Shrivel's -12/-12, Fog, Poison Apple,
          Rotten Appletree's "reduce the attacker's Health to 1"), and neither is a debuff ending. Burn Beard hit by
          Shrivel went from 27/63 to 15/51; a Dubly 62/62 attacking a Rotten Appletree was 62/1, not dead (Player.log
          2026-12-09 fight 28; the game deals that as damage). Hatball's ruling: "Dubly doesn't double debuffs, such as
          the -7 Attack from an enemy Robin Wood"; no log has a stat debuff on Dubly or Triply yet.
        '''
        def bonus(change):
            return change if (change > 0) != takes_back else 0
        return bonus(attack), bonus(health)

    @classmethod
    def gains(cls, attack, health, takes_back=False):
        '''
        The part of a change that is a bonus gained (`bonuses`, without the bonuses ending): what a card that copies
        bonuses and never gives them back takes (Echowood).
        '''
        return tuple(max(change, 0) for change in cls.bonuses(attack, health, takes_back))


class OnSupport(Event):
    '''Triggered when something '''
    def handle(self, buffed, support, stack, reason, *args, **kwargs):
        raise NotImplementedError


@functools.lru_cache(maxsize=None)
def _event_base(event_class):
    """The kind of event (OnDeath, OnStart, ...): the class an event class derives from."""
    return inspect.getmro(event_class)[1].__name__


def _pick_at_random(evt, evts, processed_events):
    """In a band the game plays in a random order (start_of_brawl.RANDOM_ORDER): which of its events still to play
    goes next, picked by the fight's rng (so a replay can steer it). Returns it and the events left."""
    tied = [e for e in (evt, *evts) if e.priority == evt.priority and e.active()]
    if len(tied) < 2:
        return evt, evts
    owner = evt.manager
    chosen = getattr(owner, 'player', owner).rng.choice(tied)
    if chosen is evt:
        return evt, evts
    processed_events.discard(evt)
    processed_events.add(chosen)
    return chosen, [evt] + [e for e in evts if e is not chosen]


class EventManager:
    def __init__(self):
        self._events = collections.defaultdict(set)

    def pretty_print(self):
        return self.__repr__()

    def register(self, event, priority=0, source=None, **kwargs):
        if not event.is_valid():
            raise ValueError

        event_base = _event_base(event)
        event = event(manager=self, source=source or self, priority=priority, **kwargs)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'{self.pretty_print()} Registered {event_base} - {event.__class__.__name__}')
        self._events[event_base].add(event)
        return event

    def unregister(self, event):
        event_base = _event_base(event.__class__)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'Unregistering {event} of type {event_base}')
        self._events[event_base] = self._events[event_base] - {event}

    def hand_over_events(self, other: 'EventManager'):
        """Registers on `other`, what this one is turned into, the events that stay through a transform."""
        for events in list(self._events.values()):
            for event in sorted(events, key=lambda event: event.seq):
                if event.kept_through_transform:
                    other.register(type(event), priority=event.priority, source=event.source, **event.kwargs)

    def registered(self, event):
        """The events of this kind that can fire now (a fight's: both players')."""
        return self._events.get(event, set())

    def get(self, event):
        """The registered events of this kind in the order they fire. The one place that leaves out the abilities of
        characters that are no longer on the board (Event.active)."""
        evts = self.registered(event)
        evts_set = set(evts)
        processed_events = set()

        if not evts:
            return

        sorting_lambda = dispatch_key
        evts = sorted(evts, key=sorting_lambda, reverse=True)
        random_bands = RANDOM_ORDER.get(event)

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

            if random_bands is not None and evt.priority in random_bands:
                evt, evts = _pick_at_random(evt, evts, processed_events)

            if evt.active():
                yield evt

            new_evts_set = self.registered(event)

            if evts_set != new_evts_set:
                evts_set = set(new_evts_set) - processed_events
                evts = sorted(evts_set, key=sorting_lambda, reverse=True)

            if not evts:
                break

    def record(self, evt):
        if evt.recorded:
            self.player.combat_records.append(Record(event=evt))

    def __call__(self, event, stack=None, *args, **kwargs):
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'{self.pretty_print()} triggered event {event}')

        # If an event stack already exists use it otherwise make a new stack
        stack = stack or EventStack()

        if not self.registered(event):  # (indexing the defaultdict added an empty entry for every miss)
            return stack

        with stack.open(*args, **kwargs) as executor:
            for evt in self.get(event):
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(f'Firing {evt} with {args} {kwargs}')
                executor.execute(evt, *args, **kwargs)
                self.record(evt)

        return stack


class EventExecutor:
    def __init__(self, stack: 'EventStack', *args, **kwargs):
        self.stack = stack
        self.args = args
        self.kwargs = kwargs

        self._react_buffer = []

    def __enter__(self):
        # logger.info(f'Opening Executor with ({self.args} {self.kwargs})')
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        for (react, rargs, rkwargs, source) in reversed(self._react_buffer):
            if logger.isEnabledFor(logging.INFO):
                logger.info(f'{source} reaction {react} ({rargs} {rkwargs})')
            source.manager(react, *rargs, **(rkwargs | {'source': source, 'stack': self.stack} | self.kwargs))

    def execute(self, event, *args, **kwargs):
        observer = observer_of(event) if watched else None
        if observer is not None:
            kind = 'OnLastBreath' if getattr(event, 'last_breath', False) else _event_base(event.__class__)
            observer('trigger', source=event.source, event=kind)
        response = event(stack=self.stack, *args, **kwargs)
        if observer is not None:
            observer('trigger_end', source=event.source)
        self.stack.stack.append(event)

        if response:
            self._react_buffer.append((*response, event))


@dataclass
class EventStack:
    stack: List[Event] = field(default_factory=list)

    def __repr__(self):
        return f'{[evt.__class__.__name__ for evt in self.stack]}'

    def __iter__(self):
        return self.stack.__iter__()

    def open(self, *args, **kwargs):
        return EventExecutor(stack=self, *args, **kwargs)

    def find(self, _lambda=lambda event: True):
        return (event for event in self.stack if _lambda(event))
