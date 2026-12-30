import logging
import pkgutil
import traceback
import typing
from collections import OrderedDict

from sbbbattlesim.action import Damage
from sbbbattlesim.events import EventManager
from sbbbattlesim.record import Record
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)

logic_path = __path__


class Character(EventManager):
    display_name = ''
    id = ''
    slay = False
    last_breath = False
    support = False
    quest = False
    flying = False
    ranged = False

    # TEMPLATE STATS
    _attack = 0
    _health = 1
    _level = 0
    _tribes = set()
    _quest_counter = 0
    _quest_event = None

    deactivated = False

    def __init__(
            self,
            player: 'Player',
            position: int,
            attack: int,
            health: int,
            golden: bool,
            tribes: typing.Iterable[typing.Union[str, Tribe]],
            cost: int,
            quest_counter: int = 0,
            *args,
            **kwargs
    ):
        super().__init__()
        self.player = player

        self.position = position
        self._base_attack = attack
        self._base_health = health
        self.golden = golden
        self.tribes = {Tribe(tribe) for tribe in tribes}
        self.cost = cost
        self.quest_counter = quest_counter

        self._damage = 0
        # The Health of bonuses a Poison Apple took in (action -> amount): their ending takes none of it away
        # (reduce_health_to_one).
        self._health_absorbed = {}
        self.slay_counter = 0
        self.dead = False
        self.left_board = False  # taken off the board: dead, or transformed into something else (Player.leave_board)
        self.died_with = None  # (attack, max health), when it is back already while its death plays: last_breath_stats
        self._death_held = False  # killed, waiting for the rest of its attack to die with (Action.hold_deaths)
        self.invincible = False
        self.attack_multiplier = 1

        self.support = None
        self.aura = None

        self._action_history = []

        self.has_attacked = False

        # The card this character is, when something else in the fight refers to that card too (a character out of a
        # Captain Croc, while a copy of the Croc is about): what it gains permanently, the card gains.
        self.card = None

    @classmethod
    def new(cls, player: 'Player', position: int, golden: bool, attack: int = None, health: int = None,
            **kwargs) -> 'Character':
        """
        A new card of this class for `player`: a token, a random summon, Mirror Mirror's plain copy. Its stats are the
        card's (golden doubled) or the `attack` and `health` given (Mirror Mirror's 1/1), plus what the player's
        "everywhere" effects give a new card of the tribes it has there (`Player.everywhere_stats`). They are its own
        stats, not a gain: Echowood doesn't share them. A character that already exists and is copied or moved (`copy()`,
        Southern Siren, Captain Croc) is not made with this: it has its stats already.
        """
        multiplier = 2 if golden else 1
        arguments = dict(tribes=cls._tribes, cost=cls._level, quest_counter=cls._quest_counter)
        arguments.update(kwargs)
        char = cls(
            player=player,
            position=position,
            golden=golden,
            attack=cls._attack * multiplier if attack is None else attack,
            health=cls._health * multiplier if health is None else health,
            **arguments
        )
        bonus_attack, bonus_health = player.everywhere_stats(char)
        char._base_attack += bonus_attack
        char._base_health += bonus_health
        return char

    def copy(self):
        new = self.__class__(**self.copy_arguments())

        for action in self._action_history:
            action.execute(new, setup=True, from_copy=True)

        return new

    def copy_arguments(self) -> dict:
        """What `copy()` makes the copy with, before it replays what this character went through."""
        return dict(player=self.player, position=self.position, golden=self.golden, attack=self._base_attack,
                    health=self._base_health, tribes=self._tribes, cost=self._level, quest_counter=self.quest_counter,
                    **self.carried_by_a_copy())

    def stand_with_one_health(self):
        """
        For an existing character brought onto a board again (Southern Siren's copy, a Phoenix Feather
        return; Romeo's Juliet sees to it herself), once it has arrived with what that board gives it: with no Health above 0 (Shrivel lowers max
        Health) it is a 1 Health character, as the game shows stats below that. Hypothesis: no log has had one.
        """
        if self.health < 1 and not self.dead:
            self._base_health += 1 - self.health

    def own_copy(self, player: 'Player', position: int) -> 'Character':
        """
        This character again, for `player`'s board, as it is by itself: its `own_stats` and what it carries. What its
        board lent it stays behind, and the board it arrives on lends it its own (Southern Siren's copies of what she
        slew, Romeo's Juliet).
        """
        attack, health, tribes = self.own_stats()
        return type(self)(player=player, position=position, attack=attack * self.attack_multiplier, health=health,
                          golden=self.golden, tribes=tribes, cost=self._level, **self.carried_by_a_copy())

    def carried_by_a_copy(self) -> dict:
        """
        What an exact copy of this character has besides its stats, as arguments for the copy's class: nothing, for
        most cards (Captain Croc: what it swallowed). Whatever copies a character passes it on: `copy()` for a copy
        that keeps what the board lends (Reduplicator, Phoenix Feather), `own_copy()` for one that doesn't. A plain copy
        (Mirror Mirror: `new`) carries nothing.
        """
        return {}

    def pretty_print(self):
        return f'''{"*" if self.golden else ""}{self.display_name}{"*" if self.golden else ""} P{self.position} ({self.attack}/{self.health}) {[tribe.value for tribe in self.tribes]}'''

    @classmethod
    def valid(cls):
        return cls._attack != 0 or cls._health != 0 or cls._level != 0

    def own_aura_stats(self) -> tuple:
        """
        (attack, health) that this card's own aura gives it now: stats it shows because of the game it is in, not
        stats it has (Scion of the Storm: +2/+2 for each spell its player has cast; Crafty: +2/+2 for each treasure).
        The aura is worked out again whenever the card arrives on a board (the card's own OnSummon or OnSpawn), so a
        copy or a character coming out of a Captain Croc doesn't take it along (own_stats). Most cards have none:
        (0, 0).
        """
        return 0, 0

    # How many extra times a Support applies to this character, on top of its player's (Empress Pea: 1, golden 2).
    # They add up: see `Support.applications`.
    extra_support_applications = 0

    def own_stats(self):
        """
        (attack, health, tribes) without what the board is lending: auras (their stats, and the tribes they added
        or took away: Crown of Atlas' Good, Cursed Throne's Monster) and supports, and the card's own aura
        (own_aura_stats: Scion of the Storm's spells, Crafty's treasures). Health ignores damage.

        What a copy, a transform or a summon of an existing character takes along. The cards differ, and each one
        follows the game:
        - Southern Siren's copy of the character it slew: this. The copy is a character of the Siren's side, so that
          side lends it its own auras and supports. A hero's aura is lent too (Big Bad Wolf's +5/+5), damage is not
          copied, and the result can be below zero.
        - Polywoggle's transform: this for the stats it had gained itself. The new character is another card, so it
          has that card's own tribes.
        - Mirror Mirror's copy: a new 1/1 of the same card, with that card's own tribes (class `_tribes`).
        - Reduplicator and Phoenix Feather: `copy()`. The copy stays on the same board, so it keeps what the board
          lends (by replaying the actions the original went through) and not `own_stats`.
        - Romeo's Juliet: this, since the game changed between 2026-12-16 and 2026-12-22 (TO-045). Before that she
          kept what she was lent when she died, and it was lent again on top.
        - Tweedle Dee's Dum: the Dee's current stats, lent ones included. In the played fights the Dum came out with
          the Support and aura stats of the Dee that died; reading `own_stats` instead made it diverge from the log
          (corpus fight 2026-12-07 #22; last seen 2026-12-21). What lent them is lent again to the new character.

        Tribes: `tribe_shift` actions record what they changed in each character they ran on, so this is exactly
        what they changed: a tribe the character has by itself (Belle's Influence, a log's tribes) stays, and an
        aura that changes no tribe (Military Leader) takes none away. A tribe change that was rolled back is not
        reversed (none of the tribe auras ends mid-fight).
        """
        lent = self._lent()
        own_attack, own_health = self.own_aura_stats()
        attack = self._base_attack - sum(action.stats_on(self)[0] for action in lent) - own_attack
        health = self._base_health - sum(action.stats_on(self)[1] - self._health_absorbed.get(action, 0)
                                         for action in lent) - own_health
        return attack, health, self._own_tribes(lent)

    def _lent(self):
        """The auras and supports on this character now, in the order they were applied."""
        from sbbbattlesim.action import Aura, Support  # (action imports this module's users)
        return [action for action in self._action_history
                if isinstance(action, (Aura, Support)) and not getattr(action, 'permanent', False)
                and self in action._char_buffer]

    def _own_tribes(self, lent):
        tribes = set(self.tribes)
        for action in reversed(lent):
            added, removed = action._tribe_changes.get(self, ((), ()))
            tribes = (tribes - set(added)) | set(removed)
        return tribes

    def change_own_tribes(self, add=(), remove=()):
        """
        A lasting change to what the character is by itself (Beauty's Influence: "Turn an Evil character Good"). It
        is made under what its side's auras do to tribes, and they still apply on top: under Beauty the character
        stays Good and Evil, under Corrupted Heartwood an Animal or Treant stays Evil. The auras that depend on a
        tribe (Dancing Sword's Evil, Fountain of Youth's Good) are then checked again (supports aren't yet: see
        Player.reevaluate_auras).
        """
        lent = self._lent()
        tribes = (self._own_tribes(lent) - set(remove)) | set(add)
        for action in lent:
            if action.tribe_shift is not None:
                before = set(tribes)
                action.tribe_shift(tribes)
                action._tribe_changes[self] = (tribes - before, before - tribes)
        self.tribes.clear()
        self.tribes.update(tribes)
        self.player.note_abilities_changed(self)
        self.player.reevaluate_auras()

    def reduce_health_to_one(self, source, reason, stack=None, for_the_brawl=False):
        """
        "Reduce Health to 1": the character's Health becomes 1, and the damage it had taken is gone. Every such hit
        on a hurt character in the logs drops the damage bracket: Tweedle Dee 55/14(-27) -> 55/1, Hercules
        38/28(-7) -> 38/1, The Nutcracker 4/16(-8) -> 4/1 (7 of 7, corpus). So its max Health is 1: Tweedle Dee's
        Last Breath, which reads the max, made a 2/110 Dum from that 55/1 golden Dee (2026-12-11-b fight 14).
        Buffs given after it add on top of the 1 (27/1 -> 28/2 -> 29/3, 2026-12-07; 51/1 -> 53/3 ...).

        What happens to a bonus it already had when that bonus ends depends on the card:
        - Rotten Appletree ("reduce the attacker's Health to 1"): the bonus is taken off the 1. A Court Wizard left
          81/1 lost a Fairy Godmother's +4/+4 and died at 77/-3 (2026-12-16 fight 29).
        - Poison Apple ("Health to 1 *this brawl*", `for_the_brawl`): the Health is 1 for the brawl, whatever it had
          before. The Nutcracker left 4/1 lost a Lady of the Lake's +4 Health and stayed 4/1 (2026-12-14 fight 9). So
          the Health of the bonuses it has now is taken in (`_health_absorbed`): their ending takes none away, and a
          copy doesn't count it as lent. Hypothesis: that the card makes the difference, not the kind of bonus
          (a Support there, an aura here); no log yet has the other two pairings.
        """
        from sbbbattlesim.action import Buff  # (action imports this module's users)
        if for_the_brawl:
            for action in self._lent_or_temporary():
                health = action.stats_on(self)[1] - self._health_absorbed.get(action, 0)
                if health:
                    self._health_absorbed[action] = self._health_absorbed.get(action, 0) + health
        Buff(reason=reason, source=source, targets=[self], health=1 - self._base_health, heal=-1, temp=False,
             sets=True, stack=stack).resolve()

    def _lent_or_temporary(self):
        """The actions on this character now whose stats come off again when they end: what it is lent (auras,
        supports) and its temporary buffs."""
        lent = self._lent()
        return [action for action in self._action_history
                if self in action._char_buffer and not getattr(action, 'permanent', False)
                and (action.temp or action in lent)]

    @property
    def death_resolved(self):
        """Dead and already gone from the board: its death has been processed (a dead character that still holds its
        slot is waiting for its death to play)."""
        return self.dead and self.left_board

    @property
    def slay(self):
        return bool([e for e in self.get('OnAttackAndKill') if e.slay])

    @property
    def last_breath(self):
        return bool([e for e in self.get('OnDeath') if e.last_breath])

    @property
    def attack(self):
        return max(self._base_attack, 0) * self.attack_multiplier

    @property
    def health(self):
        return self._base_health - self._damage

    @property
    def max_health(self):
        return max(self._base_health, 0)

    @property
    def last_breath_stats(self) -> tuple:
        """
        The (attack, health) that a Last Breath giving or dealing "my Attack" or "my Attack and Health" uses: the
        character's as it plays, which for a dead one is what it died with. Phoenix Feather's return arrives before the
        Last Breath, and what it gains on arriving doesn't count: a golden Wombats in Disguise died 30/30, came back
        96/96 (Summoning Portal, Bearstine), and its Last Breath gave 60/60 (Player.log 2026-12-23, round 17; TO-047).
        """
        return self.died_with or (self.attack, self.max_health)

    def generate_attack(
            self,
            source: ('Character', 'Hero', 'Spell', 'Treasure', 'Player'),
            target: 'Character',
            reason: 'ActionReason',
            attacking: bool = False
    ) -> Damage:
        return Damage(
            reason=reason,
            source=source,
            targets=[target],
            damage=self.attack,
        )

    @property
    def quest_active(self) -> bool:
        """Whether this character has a quest still to complete. A quest is its counter, not its card: the game logs
        `Counter:N` on a quest character that has one. A golden made by tripling has none (it carries no counter: 150
        golden Brave Princess, 97 Cinder-Ella, 215 Lancelot lines in our logs), while a golden offered in the shop
        still does (`Flags:+G Counter:3`). The quest is only progress towards a reward: the card's own ability (Brave
        Princess's Slay, Lancelot's Slay) works with or without it."""
        return self.quest and self.quest_counter > 0

    def progress_quest(self, amount):
        if self.quest_active:
            self.quest_counter -= amount
            self.player.combat_records.append(Record(source=self, quest_progress=amount))
            if self.quest_counter <= 0:
                self.player.completed_quests.append(self)


# Characters the game's random summons never pick: the card data's InPool=False (tokens, transformations, and cards a
# character gives birth to). tests/test_card_data.py checks this against CardFile.txt.
CHARACTER_EXCLUSION = (
    'SBB_CHARACTER_CAPTAINCROC',
    'SBB_CHARACTER_FROGPRINCE',
    'SBB_CHARACTER_AWOKENPRINCESS',
    'SBB_CHARACTER_EVILWOLF',
    'SBB_CHARACTER_CERBERUS',
    'SBB_CHARACTER_PUFFYPUFF',
)


class Registry(object):
    characters = OrderedDict()
    auto_registered = False
    _pools = {}  # key -> tuple of character classes, see pool()

    def __getitem__(self, item):
        return self.characters.get(item, Character)

    def __getattr__(self, item):
        return getattr(self.characters, item)

    def __contains__(self, item):
        return item in self.characters

    def register(self, name, character):
        assert name not in self.characters, name
        character.id = name
        self.characters[name] = character
        self._pools.clear()
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'Registered {name} - {character}')

    def pool(self, key, _lambda: typing.Callable[[type], bool]) -> tuple:
        """
        filter(_lambda) as a tuple, worked out once per key. For cards that summon a random character during a
        fight: scanning the whole registry each time cost more than the rest of the trigger. `key` must identify
        everything `_lambda` depends on. The order is the registry's, so rng.choice picks as it did.
        """
        found = self._pools.get(key)
        if found is None:
            found = self._pools[key] = tuple(self.filter(_lambda))
        return found

    def filter(self, _lambda: typing.Callable[[type], bool] = lambda char_cls: True):
        return (
            char_cls for id, char_cls in self.characters.items()
            if id not in CHARACTER_EXCLUSION and _lambda(char_cls)
               and char_cls._level > 1
               and not char_cls.deactivated
        )

    def autoregister(self):
        if self.auto_registered:
            return
        self.auto_registered = True

        for _, name, _ in pkgutil.iter_modules(logic_path):
            character = __import__(name, globals(), locals(), ['CharacterType'], 1)
            self.register(name, character.CharacterType)


registry = Registry()
