import collections
import enum
import logging
import typing
from dataclasses import dataclass
from enum import Enum
from typing import List
import inspect

from sbbbattlesim.events import Event, EventStack, creation_order
from sbbbattlesim.record import Record

logger = logging.getLogger(__name__)


class ActionState(Enum):
    CREATED = 1
    EXECUTED = 2
    RESOLVED = 3
    ROLLED_BACK = 4


class ActionReason(enum.Enum):
    TEST = -1
    DAMAGE_WHILE_ATTACKING = 1
    DAMAGE_WHILE_DEFENDING = 2
    SUPPORT_BUFF = 3
    RIVERWISH_SLAY = 504  # the slay Riverwish Mermaid gives: not a support buff, which Empress Pea would double
    AURA_BUFF = 4
    PLAYER_AURA = 5
    PRE_ATTACK = 6
    PRE_DEFEND = 7
    SLAY = 8
    POST_ATTACK = 9
    POST_DEFEND = 10
    DAMAGE_AND_SURVIVE = 11
    SUMMON = 12

    ANGRY_BUFF = 101
    DOUBLEY_BUFF = 102
    FRIENDLY_SPIRIT_BUFF = 103
    PUFF_PUFF_BUFF = 107
    ROBIN_WOOD_DEBUFF = 108
    ROBIN_WOOD_BUFF = 109
    ROTTEN_APPLE_TREE_HEALTH = 110
    SHOULDER_FAIRY_BUFF = 111
    WRETCHED_MUMMY_EXPLOSION = 120
    SHADOW_ASSASSIN_ON_SLAY_BUFF = 121
    WIZARDS_FAMILIAR = 122
    BROC_LEE_BUFF = 123
    WOMBATS_IN_DISGUISE_BUFF = 124
    ECHOWOOD_BUFF = 125
    DARKWOOD_CREEPER_BUFF = 126
    THE_WHITE_STAG_BUFF = 127
    GOODBOY_BUFF = 128
    EVILQUEEN_BUFF = 129
    HUNGRYHUNGRYHIPPOCAMPUS_BUFF = 130
    LORDY_BUFF = 131
    RAINBOWUNICORN_BUFF = 132
    ASHWOOD_ELM_BUFF = 133
    BEARDEDVULTURE_BUFF = 134
    HEARTWOOD_BUFF = 135
    FAIRY_GODMOTHER_BUFF = 136
    PRINCEARTHUR_BUFF = 137
    ONIKING_BUFF = 138
    BEARSTINE_BUFF = 139
    ROMEO_BUFF = 140
    SPELL_WEAVER = 141
    CRAFTY_BUFF = 142
    STORM_KING_BUFF = 143
    AON_BUFF = 144
    PRINCESS_WIGHT_BUFF = 145
    BOSSY_BUFF = 146
    TWEEDLEDEE_BUFF = 147
    JORM_ON_SLAY_BUFF = 148
    BURNING_TREE_BUFF = 149
    WATER_WRAITH_BUFF = 150
    LANCELOT_SLAY = 151
    VAINPIRE_SLAY = 152
    CHUPACABRA_SLAY = 153
    JORMUNGANDR_SLAY = 154
    GRIMSOUL_SLAY_TRIGGER = 155
    PRINCESS_PEA_BUFF = 157

    ANCIENT_SARCOPHAGUS = 201
    BAD_MOON = 202
    BOOK_OF_HEROES = 203
    DEEPSTONE_MINE = 204
    CLOAK_OF_THE_ASSASSIN = 205
    CORRUPTED_HEARTWOOD = 206
    CROWN_OF_ATLAS = 207
    DRAGON_NEST = 208
    EASTER_EGG = 209
    EYE_OF_ARES = 210
    FAIRY_QUEENS_WAND = 211
    FOUNTAIN_OF_YOUTH = 212
    MONKEYS_PAW = 213
    JACKS_JUMPING_BEANS = 214
    OTHER_HAND_OF_VEKNA = 215
    MAGIC_SWORD = 216
    COIN_OF_CHARON = 217
    POWER_ORB = 218
    NOBLE_STEED = 219
    SIX_OF_SHIELDS = 220
    RING_OF_METEORS = 221
    RING_OF_RAGE = 222
    RING_OF_REVENGE = 223
    NEEDLE_NOSE_DAGGERS = 224
    DANCING_SWORD = 225
    SHEPHERDS_SLING = 226
    SKYCASTLE = 227
    STING = 228
    STONEHELM = 229
    SWORD_OF_FIRE_AND_ICE = 230
    TELL_TALE_QUIVER = 231
    TREE_OF_LIFE = 232
    SPEAR_OF_ACHILLES = 233
    SUMMONING_PORTAL = 234
    MONSTER_MANUAL_BUFF = 235
    EYE_OF_ARES_BUFF = 236
    MOONSONG_HORN_BUFF = 237
    SUMMONING_PORTA = 238
    EXPLODING_MITTENS_DAMAGE = 239
    HELM_OF_THE_UGLY_GOSLING = 240
    DRACULAS_SABER_BUFF = 241
    IVORY_OWL_BUFF = 242
    ROUND_TABLE_BUFF = 243
    SINGINGSWORD_BUFF = 244
    CURSED_THRONE = 245
    RADIANT_PRISM = 246

    EVELLA_BASE_BUFF = 301
    EVELLA_ANIMAL_BUFF = 301
    MERLIN_BUFF = 302
    POTION_MASTER_BUFF = 303
    GEPPETTO_BUFF = 304
    JACKS_GIANT_BUFF = 305
    MRS_CLAUS_BUFF = 306
    FATES_BUFF = 307
    KRAMPUS_BUFF = 308
    CHARON_BUFF = 309
    SAD_DRACULA_SLAY = 310
    MIHRI_BUFF = 311
    FALLEN_ANGEL_BUFF = 312
    PUP_BUFF = 313
    BEAUTY_TRIBE_SHIFT = 314
    TROPHY_HUNTER_ATTACK_BUFF = 315
    BIG_BAD_WOLF_BUFF = 316

    BLESSING_OF_ATHENA = 401
    LUNAS_GRAVE = 402
    RIDE_OF_THE_VALKYRIES = 403
    SUGAR_AND_SPICE = 404
    MAGIC_RESEARCH = 405
    WITCHS_BREW = 406
    GIGANTIFY = 407
    HUGEIFY = 408
    STONE_SKIN = 409
    WORM_ROOT = 410
    BEAUTYS_INFLUENCE = 411
    MERLINS_TEST = 412
    QUEENS_GRACE = 413
    FLOURISH = 414
    TOIL_AND_TROUBLE = 415

    SMITE = 450
    EARTHQUAKE = 451
    SHRIVEL = 452
    FALLING_STARS = 453
    FIREBALL = 454
    LIGHTNING_BOLT = 455
    POISON_APPLE = 456
    FOG = 457
    GINGERBREAD_KNIGHT_BUFF = 458

    COPYCAT_PROC = 501
    MEURTE_PROC = 502
    TROPHY_HUNTER_PROC = 503

    def pretty_print(self):
        return ' '.join([word.capitalize() for word in self.name.split('_')])


class Action:
    def __init__(
            self,
            reason: ActionReason,
            source: ('Character', 'Treasure', 'Hero', 'Spell'),
            targets: (typing.List['Character'], None) = None,
            _lambda=None,
            priority: int = 0,
            multiplier: int = 1,
            attack: int = 0,
            health: int = 0,
            damage: int = 0,
            heal: int = 0,
            event: (Event, None) = None,
            _action=None,
            tribe_shift=None,
            temp: bool = False,
            takes_back: bool = False,
            permanent: bool = False,
            *args,
            **kwargs
    ):
        self.seq = next(creation_order)  # breaks ties on priority (events.creation_order)
        self.reason = reason
        self.source = source
        self.targets = targets or []
        self._lambda = _lambda or (lambda _: True)
        # Does the player re-check who this action applies to when a character's abilities or tribes change
        # (Player.reevaluate_auras)? Only actions with a condition on the character (`_lambda`) can change their mind.
        # (A condition on what the player started with isn't one: see `count_starting_board`.)
        self.conditional = _lambda is not None
        self._action = _action
        # `tribe_shift(tribes)` changes the set of tribes it is given, in place: an aura that turns characters Good,
        # Evil, Monster... It is run on a character's own tribes and what it changed is recorded in `_tribe_changes`,
        # so Character.own_stats can tell what the board lent a character from what it is.
        self.tribe_shift = tribe_shift
        self._tribe_changes = {}  # char -> (tribes this added, tribes this took away)
        self.priority = priority
        self.multiplier = multiplier
        # Lent by the board: taken off when the character comes onto a board again (`Player.spawn`: a Phoenix
        # Feather return, a Reduplicator copy), which lends it again what it lends. Auras and Supports are; a
        # permanent Support isn't. This is not the game's "this brawl": within a brawl a "this brawl" bonus is kept
        # like a permanent one, through a return too (a Nian with Good Boy's this-brawl bonus died 36/25 and Phoenix
        # Feather brought it back 36/25; a Hercules kept Jack's Jumping Beans' and Good Boy's the same way: a shared
        # game's log, rounds 12 and 13), and copies keep it (Hatball: Southern Siren's copy keeps this-brawl bonuses).
        # So "this brawl" effects use temp=False, and `permanent` (below) tells the two apart where it matters.
        self.temp = temp
        # "Permanently", in the card's text: the character's card keeps it once the brawl is over. During the brawl that
        # shows only where the card itself is read again: a copy of the Captain Croc it was in (Character.card).
        self.permanent = permanent
        # This action takes back a bonus given earlier (see `_lose_max_health`), as opposed to being a debuff.
        self.takes_back = takes_back

        self.attack = attack * self.multiplier
        self.health = health * self.multiplier
        self.damage = damage
        self.heal = heal

        self.event = event

        self.args = args
        self.kwargs = kwargs

        self.state = ActionState.CREATED
        self._char_buffer = set()
        self._killed_char_buffer = set()
        self._after_resolve = []  # effects (a Donkey's summon with no room) that wait for the deaths this action causes
        self._event_buffer = collections.defaultdict(list)

        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'New {self} atk={self.attack} hp={self.health} dmg={self.damage} heal={self.heal} temp={self.temp} from_event_aura={self.event is not None}')

    def __str__(self):
        return self.__repr__()

    def __repr__(self):
        return f'{self.reason} {self.source.pretty_print()}'

    def stats_on(self, char) -> tuple:
        '''(attack, health) this action gives `char`: the same for every character it reaches, except a Support's
        (Support.stats_on).'''
        return self.attack, self.health

    def _apply(self, char, *args, **kwargs):
        '''
        This is the core of any Action class and should not be touched unless you are making changes to ALL effects
        This should never be accessed outside an Action class or subclass
        '''
        attack, health = self.stats_on(char)
        if attack != 0 or health != 0:
            char._base_attack += attack
            char._base_health += health
            if self.permanent and char.card is not None:
                char.card.gain(attack, health)
            if self.takes_back and health < 0:
                char._damage -= min(char._damage, -health)

            # TRIGGER ON BUFF
            char('OnBuff', reason=self.reason, source=self.source, attack=attack * char.attack_multiplier,
                 health=health, *args, **kwargs)

        if self.damage > 0:
            if char.invincible and self.reason != ActionReason.DAMAGE_WHILE_DEFENDING:
                char('OnDamagedAndSurvived', damage=0, reason=ActionReason.DAMAGE_AND_SURVIVE, action=self, *args, **kwargs)
                return
            char._damage += self.damage
            observer = getattr(char.player, 'observer', None)
            if observer is not None:
                observer('damage', source=self.source, target=char, amount=self.damage)

        if self.heal > 0 or self.heal == -1:
            char._damage = 0 if self.heal == -1 else max(char._damage - self.heal, 0)

        if self.damage or self.health:
            if char.health <= 0:
                char.dead = True
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(f'{char.pretty_print()} marked for death in execution')
            elif self.damage > 0:
                char('OnDamagedAndSurvived', damage=self.damage, reason=ActionReason.DAMAGE_AND_SURVIVE, action=self,
                     *args, **kwargs)

    @staticmethod
    def _lose_max_health(char, amount):
        '''
        Max health goes down by `amount` because a bonus ended (a support's or aura's giver left, a temporary buff ran
        out, or a doubled/copied share of one: Dubly, Empress Pea). The game keeps a damaged character's current health
        as it was unless it is now above its new max: Dubly 18/18 hit down to 5 health stays at 5 when Fanny's support
        ends and its max falls to 10 (Player.log 2026-12-09 fight 23). So the damage shrinks by what max health lost,
        down to none. A debuff (Shrivel) is not this: it takes current health away too, whatever damage there is.
        '''
        char._damage -= min(char._damage, amount)
        char._base_health -= amount

    def _clear(self, char, *args, **kwargs):
        '''
        This is the core function to specify how to reverse an action and should not be touched unless you are making changes to ALL effects
        This should never be accessed outside an Action class or subclass
        '''
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'Clearing char {char.pretty_print()}')
        attack, health = self.stats_on(char)
        health -= char._health_absorbed.pop(self, 0)  # (a Poison Apple took it in: Character.reduce_health_to_one)
        if health != 0:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'health to clear: {health} ; damage {char._damage} ; health {char._base_health}')
            self._lose_max_health(char, health)
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'health after clear: {health} ; damage {char._damage} ; health {char._base_health}')

            if char.health <= 0:
                char.dead = True
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(f'{char.pretty_print()} marked for death B')
                self._killed_char_buffer.add(char)

        if attack != 0:
            char._base_attack -= attack

        char('OnBuff', reason=self.reason, source=self.source, attack=-1*attack,
             health=-1*health, takes_back=True)

        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'finished clearing char {char.pretty_print()}')

    def _register(self, char, *args, **kwargs):
        if not self.event:
            return

        # Apply Events
        for _ in range(self._event_count(char)):
            registered = char.register(self.event, priority=self.priority, source=self.source, *args, **kwargs)
            self._event_buffer[char].append(registered)
        self._abilities_changed(char)

    @staticmethod
    def _abilities_changed(char):
        # (the player re-checks the conditions on its characters that name what they can do or are, once the effect
        # that changed it is done: Cloak of the Assassin's "characters with Slay")
        note = getattr(char.player, 'note_abilities_changed', None)
        if note is not None:
            note(char)

    def _event_count(self, char):
        """How many times this action's event is registered on a character."""
        return self.multiplier

    def _unregister(self, char, *args, **kwargs):
        if not self.event:
            return

        # Unregister Events
        events = self._event_buffer[char]
        for e in events:
            char.unregister(e)
        self._abilities_changed(char)

    def _shift_tribes(self, char, setup):
        before = set(char.tribes)
        self.tribe_shift(char.tribes)
        added, removed = char.tribes - before, before - char.tribes
        if setup and not (added or removed):
            # The board of a fight comes from a log, whose tribes may already have this applied. Then what it does
            # is what it does to the card's own tribes.
            own = set(char._tribes)
            shifted = set(own)
            self.tribe_shift(shifted)
            added, removed = shifted - own, own - shifted
        self._tribe_changes[char] = (added, removed)

    def execute(self, *characters, **kwargs):
        setup = kwargs.get('setup', False)
        for char in characters or self.targets:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'{self} execute ({char.pretty_print()}, {kwargs})')

            # (target_id, target_attack and target_health were filled in here, reading the target's stats for every
            # record, but nothing reads them)
            record = Record(
                reason=self.reason,
                source=self.source,
                target=char,
                attack=self.attack,
                health=self.health,
                damage=self.damage,
                heal=self.heal,
            )
            self.source.player.combat_records.append(record)
            if char.player is not self.source.player:  # (it was added twice when they were the same player)
                char.player.combat_records.append(record)

            if not self._lambda(char) or char in self._char_buffer:
                continue

            args = self.args
            kwargs = self.kwargs | kwargs
            self._char_buffer.add(char)
            char._action_history.append(self)

            if self.event:
                self._register(char, *args, **kwargs)
            if not setup and (self.attack or self.health or self.damage or self.heal):
                self._apply(char, *args, **kwargs)

            if self.tribe_shift is not None:
                self._shift_tribes(char, setup)
                self._abilities_changed(char)
            if callable(self._action):
                self._action(char)
                self._abilities_changed(char)  # (Trophy Hunter makes Last Breaths into Slays)

        self.state = ActionState.EXECUTED
        return self

    def update(self, attack=0, health=0, targets=None, *args, **kwargs):
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'{self} updating (attack={attack}, health={health}) >>> {targets} ({args}, {kwargs})')
        args = (*self.args, *args)
        kwargs = self.kwargs | kwargs

        before = {char: self.stats_on(char) for char in self._char_buffer}
        self.attack += attack
        self.health += health

        if attack != 0 or health != 0:
            for char in self._char_buffer:
                (attack_before, health_before), (attack_now, health_now) = before[char], self.stats_on(char)
                attack_change, health_change = attack_now - attack_before, health_now - health_before
                char._base_attack += attack_change
                char._base_health += health_change
                char('OnBuff', reason=self.reason, source=self.source, attack=attack_change * char.attack_multiplier,
                     health=health_change, *args, **kwargs)

        return self

    def roll_back(self, *characters, **kwargs):
        # A dead character keeps the stats it died with: an aura or support that ends after it died (its giver died
        # later, killed by what the death set off) is not taken off it, so its Last Breath gives what it had (Empress
        # Pea gave her full Attack though the Sporko supporting her had died first). It still comes off if it is
        # brought back (spawn rolls back its temporary effects by name).
        char_iter = characters or {char for char in self._char_buffer
                                   if not char.death_resolved}
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'{self} rolling back >>> {[char.pretty_print() for char in char_iter]}')
        for char in char_iter:
            if char not in self._char_buffer:
                continue
            self._char_buffer.remove(char)
            self._killed_char_buffer.add(char)

            args = self.args
            kwargs = self.kwargs | kwargs

            if self.event:
                self._unregister(char, *args, **kwargs)
            if self.attack or self.health or self.damage or self.heal:
                self._clear(char, *args, **kwargs)

        self.handle_deaths(*characters)
        self.state = ActionState.ROLLED_BACK

    def resolve(self):
        if self.state in (ActionState.CREATED, ActionState.ROLLED_BACK):
            self.execute()
        elif self.state in (ActionState.RESOLVED,):
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'{self} ALREADY RESOLVED')
            return

        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'RESOLVING DAMAGE FOR {self}')
        self.handle_deaths()
        self.state = ActionState.RESOLVED
        self._run_after_resolve()

    def after_resolve(self, effect):
        """Do `effect()` once this action has resolved and the characters it killed are gone (at once if it has.)"""
        if self.state == ActionState.RESOLVED:
            effect()
        else:
            self._after_resolve.append(effect)

    def _run_after_resolve(self):
        while self._after_resolve:
            self._after_resolve.pop(0)()

    def _take_dead(self, *characters):
        """The characters this action killed that haven't been dealt with yet; they're no longer its to handle."""
        char_iter = set(characters) or self._char_buffer.copy()
        # (not graveyard membership: Humpty Dumpty takes himself out of it, and was despawned again and again)
        dead = [char for char in char_iter | self._killed_char_buffer
                if char.dead and not char.left_board and not getattr(char, '_death_held', False)]
        self._char_buffer = self._char_buffer - char_iter
        return dead

    def handle_deaths(self, *characters):
        dead = self._take_dead(*characters)
        if dead:
            die_together(dead, first=self.source.player, reason=self.reason)

    @staticmethod
    def hold_deaths(*actions: 'Action'):
        """
        The characters these (executed) actions killed die only when they are resolved (resolve_together): what
        happens in between (an attack's slay) doesn't play their deaths. A slay that buffed its dead attacker played
        the attacker's death on its own, while the other fighter, dead too, still held its slot and its auras.
        """
        for action in actions:
            for char in action._char_buffer | action._killed_char_buffer:
                if char.dead:
                    char._death_held = True

    @staticmethod
    def resolve_together(*actions: 'Action', after_leaving=None, attacker=None, after_death_of=None):
        """
        Resolves actions whose characters die at the same moment, as one death (die_together): the two hits of an
        attack. (Resolving them one by one played the first one's deaths while the second's dead still held their
        slots.) `after_leaving()` runs once the dead have left the board, before their deaths' effects (an attack's
        slay), or straight away if nobody died. `attacker`: the attacking player; `after_death_of`: the attacking
        character and its "after I attack" (die_together), which also plays if nobody died.
        """
        for action in actions:
            if action.state in (ActionState.CREATED, ActionState.ROLLED_BACK):
                action.execute()
        for action in actions:
            for char in action._char_buffer | action._killed_char_buffer:
                char._death_held = False
        dead, reasons = [], {}
        for action in actions:
            if action.state == ActionState.RESOLVED:
                continue
            for char in action._take_dead():
                if char not in reasons:
                    dead.append(char)
                    reasons[char] = action.reason
        if dead:
            die_together(dead, first=actions[0].source.player, reasons=reasons, after_leaving=after_leaving,
                         attacker=attacker, after_death_of=after_death_of)
        else:
            if after_leaving is not None:
                after_leaving()
            if after_death_of is not None:
                after_death_of[1]()
        for action in actions:
            if action.state != ActionState.RESOLVED:
                action.state = ActionState.RESOLVED
                action._run_after_resolve()


def _death_priority(event, arrivals):
    """
    The priority a death event plays at, in a step whose deaths will bring cards out of the hand at `arrivals` (the
    priorities of those hand summons that arrive before the other Last Breaths: Time Flies). A Last Breath that
    doesn't summon plays just after them, on either side, so what it does can reach the card that came out: played
    fights had Good Boy's buff reach the Time Flies his death brought out, and the other side's Wretched Mummy hit a
    Time Flies that came out with it (TO-022). Last Breaths that summon (Black Cat's Cat) keep their usual priority,
    so they still take the slot before Time Flies.
    """
    if not event.last_breath or event.summons or not arrivals:
        return event.priority
    return min(event.priority, min(arrivals) - 5)


def die_together(characters, first=None, reasons=None, after_leaving=None, attacker=None, after_death_of=None,
                 **kwargs):
    """
    Characters that die at the same moment (the two fighters of an attack, the targets of one spell or effect) die
    together, as the game plays it:

    1. they all leave the board, so whatever is summoned next can take any slot they freed (a Trojan Donkey hit by an
       Ancient Sarcophagus, a Last Breath);
    2. the effects watching for deaths (Ancient Sarcophagus, Queen of Hearts, Water Wraith, Ring of Thunder, ...) play
       out, each with everything it sets off: a character it kills dies, its Last Breath included, there and then;
    3. then the Last Breaths of the characters that died.

    In the logs: "units die, trigger sarco, hits donkey, donkey summons in slot vacated by dead unit"; Empress Pea's
    Last Breath after the Sarcophagus that her trade set off had killed Sporko; Princess Peep, killed by that
    Sarcophagus, summoning her Sheep (into the slot of the Puff Puff that died with the trade) before Puff Puff's own
    Last Breath. All of them are one order of the characters' death events, by priority, so the effects that come
    before Last Breaths by priority (Phoenix Feather, Charon, Coin of Charon) and after them (Mordred, Time Flies) keep
    their place, except that a Time Flies coming out of the hand goes before the Last Breaths that don't summon, on
    both sides (`_death_priority`, TO-022); at the same priority the watching effects come before the Last Breaths.

    Among the Last Breaths of one priority (TO-040, from 83 logged death steps with two or more Last Breaths):
    a. those that summon come before those that don't, on both sides: a Three Big Pigs, attacked by a Wretched
       Mummy, filled the board with its Pigs before the Mummy's Last Breath killed a character and freed a slot;
       Princess Peep's, Papa Bear's or Black Cat's before a Friendly Spirit's, Monster Book's or Puff Puff's on the
       attacking side. Three Big Pigs' plays after the other summoning ones (`OnDeath.summon_rank`).
    b. then the attacking side's before the other side's (in an attack: `attacker`). Elsewhere the first player's
       (combat.fight's seats), or `first` outside a fight.
    c. then on one side from the highest slot, as the log lists the deaths (two Friendly Spirits, two Black Cats,
       two Wombats in Disguise: the attacked one at slot 1 played after the one at slot 5).

    `first`: the player whose characters come first outside a fight (combat.fight gives the players their seats).
    `attacker`: in an attack, the attacking player, whose characters come first.
    `reasons`: each character's reason for its death events, if not `kwargs['reason']`.
    `after_leaving()`: runs between 1 and 2 (an attack's slay: see combat.attack).
    `after_death_of`: (character, effect), an attacker with an "after I attack" ability (Copycat). It splits 2 and 3
    in two: everything that character's own death sets off (if it died), then `effect()`, then everything the other
    deaths set off (TO-044). A Copycat that died attacking had its Time Flies, Mordred's summon and Ring of Thunder
    before the Last Breaths it triggered; those came before the Last Breath and the death watchers of what it killed.
    """
    kwargs.pop('kill', None)
    kwargs.setdefault('reason', None)
    dead = []
    for char in characters:
        if char not in dead:
            dead.append(char)
    if not dead:
        return
    players = []
    for player in ([] if first is None else [first]) + [char.player for char in dead]:
        if player not in players:
            players.append(player)
    if attacker is not None:
        players.sort(key=lambda player: player is not attacker)
    elif all(getattr(player, 'seat', None) is not None for player in players):
        players.sort(key=lambda player: player.seat)
    dead.sort(key=lambda char: (players.index(char.player), -char.position))

    def death_kwargs(char):
        return kwargs | {'reason': reasons[char]} if reasons and char in reasons else kwargs

    # A dead character with a Last Breath keeps its slot until the slays have played, the others leave at once (the
    # attacker's slays see to what they leave behind): a Southern Siren that died slaying summoned its copy into its
    # own slot, while a Princess Peep that died slaying under Trophy Hunter put her slay Sheep around hers, then her
    # Last Breath's Sheep into it (2026-12-16: a Siren with no free slot but its own, a golden Peep, a Pea).
    holding = [char for char in dead if char.last_breath and char in getattr(after_leaving, 'slayers', ())]

    def leave(chars):
        for char in chars:
            char.player.leave_board(char, hold_slot=char in holding, **death_kwargs(char))
        # Their auras and supports end as they leave, before anything else happens (a Sarcophagus that fired for one
        # of them hit a character that a Soltak Ancient dying alongside had kept from harm). What they gave each
        # other stays on them (roll_back leaves the dead as they died).
        for char in chars:
            char.player.drop_effects(char)

    leave(dead)
    if after_leaving is not None:
        after_leaving()
    for char in holding:
        char.player.release_slot(char)

    if after_death_of is None:
        _play_deaths(dead, death_kwargs)
        return
    fighter, effect = after_death_of
    _play_deaths([char for char in dead if char is fighter], death_kwargs)
    effect()
    _play_deaths([char for char in dead if char is not fighter], death_kwargs)


def _play_deaths(dead, death_kwargs):
    """What the deaths of `dead` (in order, off the board already) set off: steps 2 and 3 of die_together."""
    stack = EventStack()
    queue = []
    # (a character that died, came back and dies again while its first death still plays: each death has its own stats)
    earlier_deaths = [(char, char.died_with) for char in dead]
    for char in dead:
        char.died_with = None
    # The hand summons these deaths will set off, read before any death event plays (TO-022).
    arrivals = [event.priority for char in dead for event in char._events.get('OnDeath', ())
                if event.arrives_before_other_last_breaths and event.hand_summon_pending()]
    for index, char in enumerate(dead):
        char_kwargs = death_kwargs(char)
        for event in char._events.get('OnDeath', ()):
            summons = not event.last_breath or event.summons
            queue.append(((-_death_priority(event, arrivals), bool(event.last_breath), not summons,
                           event.summon_rank if summons else 0, index, event.seq), event, char,
                          char_kwargs))
    queue.sort(key=lambda entry: entry[0])
    # What reacts to a side's Last Breaths (Muerte doubling one) comes straight after the last of them, before what the
    # deaths set off after that (a Time Flies): a Baby Bear's two Papa Bears took the free slots first (TO-048). The
    # one executor of a side's Last Breaths reacts to the last one played first, so that is the one Muerte doubles.
    last_breaths = {}  # player -> the executor of its Last Breaths
    to_play = collections.Counter(char.player for _, event, char, _ in queue if event.last_breath)

    def play(event, char, char_kwargs):
        if event not in char._events.get('OnDeath', ()) and not char.player.is_on_board(char):
            return  # (gone since: one Last Breath can take another's place)
        # A character that is back on the board (Phoenix Feather's return plays before the rest) has had what its side
        # lent it taken off and lent again as it arrived, so the events it died with are no longer the ones it holds.
        # It died, though: its death still sets off what it set off (a Court Wizard's bonus attack for the Royal that
        # was attacked and killed, whether or not a Phoenix Feather brought it back).
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'Firing {event} for {char.pretty_print()}')
        executor = stack.open(**char_kwargs)
        if event.last_breath:
            executor = last_breaths.setdefault(char.player, executor)
        executor.execute(event, **char_kwargs)
        if event.recorded:
            char.player.combat_records.append(Record(event=event))

    for _, event, char, char_kwargs in queue:
        play(event, char, char_kwargs)
        if event.last_breath:
            to_play[char.player] -= 1
            if not to_play[char.player] and char.player in last_breaths:
                last_breaths[char.player].__exit__(None, None, None)
    for char, died_with in earlier_deaths:
        char.died_with = died_with


class Damage(Action):
    def __init__(self, temp=False, *args, **kwargs):
        super().__init__(temp=False, *args, **kwargs)


class Heal(Action):
    def __init__(self, temp=False, *args, **kwargs):
        super().__init__(temp=False, *args, **kwargs)


class Buff(Action):
    def __init__(self, temp=False, *args, **kwargs):
        super().__init__(temp=temp, *args, **kwargs)


class Support(Buff):
    """
    What a Support gives the characters it supports: the difference the supporter makes. One *application* of it is
    its stats (`attack`, `health`: the card's, plus its hero's `support_bonus`, Pup the Magic Dragon's +2/+1) and one
    copy of each ability it grants (`event`: Riverwish Mermaid's Slay, Baba Yaga's extra Slay triggers). A Support applies to a character
    `applications(char)` times, and that one count is used for its stats, its granted abilities and the extra
    triggers they give. What a granted ability does later (Riverwish's +1/+1 on a slay) is not a support bonus, so
    nothing multiplies it again.

    applications = 1 + the player's extras (Evil Eye: 1, 2 with a Mimic) + the character's (Empress Pea: 1, golden 2).
    The extras add, they don't multiply. Evidence:
    - Pea alone, 2 applications: Player.log 2026-12-08 fight 15 (2 Riverwish copies x (1 + 2 x 2 golden Baba
      triggers) = 10 slay triggers).
    - Regular Pea with Evil Eye, 3: Player.log 2026-12-11 fight 16 (a golden Baba Yaga died: Pea lost 18 Attack, 3 x
      6, beside a Lancelot that lost 12); shared log s49742a6...-1 fight 12 (3 golden Riverwish copies x (1 + 3 x 2 +
      3 x 1) triggers = +60/+60 on one kill).
    - Golden Pea with Evil Eye, 4: the same shared log, fight 14 (a golden Baba died under Pup the Magic Dragon: Pea
      lost 32/4, 4 x (6+2)/(0+1)) and fight 13 (4 copies x (1 + 4 x 2 + 4 x 2) triggers = +136/+136).
    - Evil Eye with a Mimic, 3; and Pea, Evil Eye and a Mimic, 1 + Pea's + 2: Hatball Fork ("With Mimic, your
      Supports apply two extra times"; Pea's ability "works like an Evil Eye that only affects her"). Hypothesis: no
      log has had a Mimic with Evil Eye.

    A Support lasts while its supporter is on the board, and rolls back when it leaves (taking back what it gave each
    character). `permanent=True` is for the ones that give stats for good ("Treant Support: At the start of each
    brawl, +2/+2 permanently"): they keep their stats when the supporter leaves, and a copy or transform of the
    supported character keeps them too.

    The hero's support bonus (Pup: "Your characters with Support give an additional +2/+1") is part of what a Support
    lends while its supporter stands behind: not of a permanent one's start-of-brawl stats. A Heartwood Guardian under
    Pup gave its Treants +2/+2, not +4/+3 (a played fight of 2026-12-14, round 13; no other log has a Pup Heartwood).
    Whether Evil Eye and Empress Pea multiply the Heartwood's buff: hypothesis (card text; no log has had them together).
    """
    def __init__(self, source=None, attack: int = 0, health: int = 0, permanent: bool = False, *args, **kwargs):
        kwargs = dict(reason=ActionReason.SUPPORT_BUFF, temp=not permanent, permanent=permanent) | kwargs

        if not permanent:
            bonus_attack, bonus_health = source.player.hero.support_bonus
            attack += bonus_attack
            health += bonus_health

        super().__init__(source=source, attack=attack, health=health, *args, **kwargs)

    def applications(self, char) -> int:
        """How many times this Support applies to `char` (see the class)."""
        return 1 + self.source.player.extra_support_applications + char.extra_support_applications

    def stats_on(self, char) -> tuple:
        applications = self.applications(char)
        return self.attack * applications, self.health * applications

    def _event_count(self, char):
        return self.applications(char)

    def _clear(self, char, *args, **kwargs):
        if not self.permanent:
            super()._clear(char, *args, **kwargs)


class Aura(Buff):
    '''
    What a card on the board (or a hero, a treasure) lends characters while it is there. `in_hand(char)` gives the
    (attack, health) a card in the hand is shown with, for an aura that lends it something else there than it would
    on the board (one that counts the characters its player starts with: Monkey's Paw).
    '''

    def __init__(self, *args, in_hand=None, **kwargs):
        self.in_hand = in_hand
        kwargs = dict(reason=ActionReason.AURA_BUFF, temp=True) | kwargs

        super().__init__(*args, **kwargs)

    def stats_in_hand(self, char) -> tuple:
        '''(attack, health) this aura has in the stats a card in its player's hand is shown with.'''
        if self.in_hand is not None:
            return self.in_hand(char)
        return self.stats_on(char) if self._lambda(char) else (0, 0)

