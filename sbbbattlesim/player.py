import collections
import logging
import typing
from collections import OrderedDict, defaultdict
from copy import copy
from functools import cached_property

from sbbbattlesim import utils
from sbbbattlesim.action import Aura, Support, ActionReason, die_together
from sbbbattlesim.characters import registry as character_registry, Character
from sbbbattlesim.events import EventManager, OnStart, OnSetup
from sbbbattlesim.heroes import registry as hero_registry
from sbbbattlesim.record import Record
from sbbbattlesim.spells import registry as spell_registry
from sbbbattlesim.treasures import registry as treasure_registry, Treasure

logger = logging.getLogger(__name__)


class CastSpellOnStart(OnStart):
    def handle(self, *args, **kwargs):
        for _ in range(self.source.start_spell_casts(self.kwargs['spell'])):
            self.source.cast_spell(self.kwargs['spell'], trigger_onspell=False)


class Player(EventManager):
    def __init__(
            self,
            id: str,
            hero: str,
            characters: (typing.List[dict], None) = None,
            treasures: (typing.List[dict], None) = None,
            hand: (typing.List[dict], None) = None,
            spells: (typing.List[dict], None) = None,
            level: int = 0,
            raw=False,
            forked_spells: (typing.List[str], None) = None,
            spells_cast: (int, None) = None,
            knocked_out: bool = False,
            everywhere: (dict, None) = None,
            health: (int, None) = None,
            old_rules: (typing.Iterable[str], None) = None,
            *args,
            **kwargs
    ):
        # DO NOT TOUCH
        raw = True
        super().__init__()
        self.player = self
        # DO NOT TOUCH

        # Base Values
        self.id = id
        self.__characters = OrderedDict({i: None for i in range(1, 8)})
        self.treasures = []
        self.hand = []
        self._hand_auras = {}  # card in the hand -> the aura it gives from there (see _hand_aura)
        self.spells = spells or []
        self.forked_spells = set(forked_spells or ())  # dearer spells that Forking Rod was seen to double
        self.auras = set()
        self._abilities_changed = {}  # characters whose abilities or tribes changed: see reevaluate_auras
        self.level = level
        self.rng = utils.DEFAULT_RNG  # the fight's random choices (combat.fight sets both players' to its own)
        self.observer = None  # combat.fight's observer, told of attacks, damage, deaths, summons and spells
        self.seat = None  # 0 for the first player given to combat.fight, 1 for the second (see die_together)

        # Hidden Counters
        # spells its player has cast this game (Scion of the Storm), when the input says; else worked out from the
        # board's Scions at the start of the fight, which only bounds it (StormKingOnStart). A count given is the
        # count: the tracker knows yours from the log, exactly (it isn't checked against the board's Scions).
        self._spells_cast = spells_cast
        self.spells_cast_given = spells_cast is not None
        # what this player's "everywhere" effects give each new card of a tribe (see everywhere_stats). Hidden: the
        # log never says it, so the tracker learns it from what a fight shows and passes it in; none when not known.
        self.everywhere = {}
        for tribe, (attack, health) in (everywhere or {}).items():
            self.grow_everywhere(utils.Tribe(tribe), attack, health)

        # Base Setup
        # A player knocked out of the game still fights, as a ghost: its last board and treasures, but not its hero's
        # ability (TO-037). `knocked_out` says so; the tracker knows it from the hero's health at the fight's start.
        self.knocked_out = bool(knocked_out)
        # Game behaviour since changed, that this fight was played under (old_rules)
        self.old_rules = frozenset(old_rules or ())
        # The player's health as the fight starts (its hero's), when the input says (Gingerbread Knight); else unknown.
        self.health = health
        self.hero_id = hero
        if self.knocked_out:
            self.hero = hero_registry[None](player=self)  # (the plain Hero: no ability, aura or treasure doubling)
        else:
            self.hero = hero_registry[hero](player=self, *args, **kwargs)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'{self.id} registering hero {self.hero.pretty_print()} {self.hero.id}')

        if treasures:
            self.add_treasure(*treasures)

        if characters:
            for char_data in characters:
                # This does not use self.add_character as that currently uses spawn
                char = character_registry[char_data['id']](player=self, **char_data)
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(f'{self.id} registering character {char.pretty_print()}')
                self.__characters[char.position] = char

        shown_with_lent = []  # the hand cards whose stats are as the game showed them, with what the board lends
        if hand:
            for char_data in hand:
                try:
                    char_id = char_data['id']
                except KeyError:
                    char_id = char_data

                if not char_id.startswith('SBB_CHARACTER'):
                    continue

                card = self.add_character_to_hand(char_data, register=False)  # (their auras are added with the rest, below)
                if isinstance(char_data, dict) and not char_data.get('own_stats'):
                    shown_with_lent.append(card)

        # Combat values
        self.opponent = None
        self.starting_board = copy(self.__characters)
        self.starting_hand = list(self.hand)
        self.stateful_effects = {}
        self._attack_slot = None
        self.graveyard = []
        self._last_attacker = None
        self.attacked_characters = set()  # the characters being attacked right now: all the attack damages (combat.attack)
        self.bonus_attacks = []  # characters whose bonus attack (Court Wizard) waits for the attack to finish
        self.combat_records = []
        self.completed_quests = []
        self.available_quests = set([char.id for char in self.valid_characters() if char.quest_counter > 0])

        # Gather and apply auras from creatures assumed to be on the player
        # NOTE: Aura priority is independent of Support priority and this *could* change
        auras = set()
        if self.hero.aura:
            try:
                auras.update(set(self.hero.aura))
            except TypeError:
                auras.add(self.hero.aura)

        for char in self.valid_characters():
            if char.aura:
                try:
                    auras.update(set(char.aura))
                except TypeError:
                    auras.add(char.aura)

        for treasure in self.treasures:
            if treasure.aura:
                try:
                    auras.update(set(treasure.aura))
                except TypeError:
                    auras.add(treasure.aura)

        # Characters that act from the hand (Time Flies)
        auras.update(aura for char in self.hand if (aura := self._hand_aura(char)))

        for aura in auras:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'{self.id} found aura {aura}')

        self.add_aura(*auras, setup=raw)

        # Apply support buffs from creatures assumed to be on the player
        banner = self.banner_of_command
        front = (1, 2, 3, 4)
        back = (5, 6, 7)
        support_characters = self.valid_characters(_lambda=lambda char: char.position in back and char.support)
        for char in sorted(support_characters, key=lambda char: char.support.priority, reverse=True):
            support_targets = front if banner else utils.get_support_targets(char.position)
            char.support.execute(*self.valid_characters(_lambda=lambda char: char.position in support_targets), setup=raw)
        self.reevaluate_auras(setup=raw)

        # The board is as the fight starts: count what depends on that, and then take what is lent off the hand
        self.hero.count_starting_board()
        for treasure in self.treasures:
            treasure.count_starting_board()
        for card in shown_with_lent:
            self.work_out_own_stats(card)

    def note_abilities_changed(self, char: 'Character'):
        self._abilities_changed[char] = True

    def reevaluate_auras(self, setup=False):
        """
        An aura or support that applies to "characters with Slay" (Cloak of the Assassin, Muerte's Last Breath
        doubling) or to a tribe applies to a character for as long as it qualifies. A character can start or stop
        qualifying in place: a Riverwish Mermaid arrives behind it or dies, a tribe changes. Once the effect that
        changed it is done (the end of a spawn, of a character leaving the board, of the setup), every such
        condition is checked again for the characters that changed: they gain what they now qualify for and lose what
        they no longer do. (While the board is being set up from a log its stats already include everything, so
        they only gain the record of it.)
        """
        changed, self._abilities_changed = list(self._abilities_changed), {}
        if not changed:
            return
        for aura in sorted(self.auras, key=lambda aura: (aura.priority, -aura.seq), reverse=True):
            if not aura.conditional:
                continue
            for char in changed:
                if not self.is_on_board(char):
                    continue
                qualifies, has = aura._lambda(char), char in aura._char_buffer
                if qualifies and not has:
                    aura.execute(char, setup=setup)
                elif has and not qualifies and not setup:
                    aura.roll_back(char)

    def pretty_print(self):
        return f'{self.id} {", ".join([char.pretty_print() if char else "_" for char in self.characters.values()])}'

    def replace_hero(self, hero_id: str, *args, **kwargs):
        self.hero_id = hero_id
        self.hero = hero_registry[hero_id](player=self, *args, **kwargs)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'{self.id} registering hero {self.hero.pretty_print()} {self.hero.id}')

    def add_character(self, char: (str, dict, Character)) -> Character:
        if isinstance(char, str):
            char = character_registry[char].new(player=self, position=0, golden=False)
        elif isinstance(char, dict):
            char = character_registry[char['id']](player=self, **char)
        # TODO This either needs to always use spawn logic or implment something else
        self.spawn(char, char.position)
        return char

    def remove_character(self, position: int):
        char = self.__characters.get(position)
        if char:
            # TODO: This either needs to always use despawn logic or implement something else
            self.despawn(char, kill=False)

    def add_character_to_hand(self, char: (str, dict, Character), register: bool = True) -> Character:
        if isinstance(char, str):
            char = character_registry[char].new(player=self, position=0, golden=False)
        elif isinstance(char, dict):
            char = character_registry[char['id']](player=self, **char)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'{self.id} adding character {char.pretty_print()} to hand')
        self.hand.append(char)
        if register and (aura := self._hand_aura(char)):
            self.add_aura(aura)
        return char

    def remove_from_hand(self, char: Character):
        """Takes a card out of the hand (summoned, say), and with it the aura it gave from there."""
        self.hand.remove(char)
        aura = self._hand_auras.pop(char, None)
        if aura:
            self.auras.discard(aura)
            aura.roll_back()

    def _hand_aura(self, char: Character):
        """
        The aura a card gives while it waits in the hand (`hand_aura` on its class: Time Flies' "when one of your
        characters dies, summon me from your hand"), or None for the cards that give none. Each card gives its own,
        since each acts for itself ("summon me"): it is added when the card enters the hand and rolled back when the
        card leaves it (remove_from_hand). Copies act in the order they are in `hand`.
        """
        hand_aura = getattr(char, 'hand_aura', None)
        if hand_aura:
            self._hand_auras[char] = hand_aura
        return hand_aura

    def summon_from_hand(self, position: int, card: Character) -> bool:
        """
        Summons a card from the hand where a character died (Time Flies, Mordred): into the first free slot in the
        usual spawn order from `position`, and out of the hand. With no room it stays in the hand. True if it came.
        """
        if card not in self.hand or not self.has_room:
            return False
        self.remove_from_hand(card)  # (first, so that a death its arrival sets off doesn't bring it out again)
        self.summon(position, [card])
        return True

    def add_treasure(self, *treasure_ids: typing.List[str]):
        for treasure_id in treasure_ids:
            if len(self.treasures) >= 3:
                return

            treasure = treasure_registry[treasure_id]
            # Mimic: +1 for every treasure of the player. Celestial Tiger: +1 for its level 2 and 3 treasures (a ghost's
            # hero has no ability, so none there). They add up.
            mimic = any(treasure_registry[other_id].is_mimic for other_id in treasure_ids)
            collector = 0 < treasure._level <= self.hero.doubles_treasures_up_to_level
            multiplier = int(mimic) + int(collector)
            treasure = treasure(player=self, multiplier=multiplier)
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'{self.id} Registering treasure {treasure.pretty_print()}')
            self.treasures.append(treasure)

    def start_spell_casts(self, spell_id: str) -> int:
        """
        How many times a spell the player starts the fight with is cast: once, plus what each treasure adds
        (`Treasure.extra_casts`: Wand of Weirding, Forking Rod; `forked_spells` tells the Rod about discounted
        spells).
        """
        return 1 + sum(treasure.extra_casts(spell_id) for treasure in self.treasures)

    @property
    def banner_of_command(self):
        return 'SBB_TREASURE_BANNEROFCOMMAND' in [treasure.id for treasure in self.treasures]

    @property
    def extra_support_applications(self) -> int:
        """How many extra times each of this player's Supports applies, from its treasures (Evil Eye: 1, 2 with a
        Mimic). A character can add its own (Empress Pea): `Support.applications`."""
        return sum(treasure.extra_support_applications() for treasure in self.treasures)

    def add_aura(self, *auras: Aura, **kwargs):
        auras = sorted(set(auras), key=lambda aura: (aura.priority, -aura.seq), reverse=True)

        for aura in auras:
            aura.execute(*self.valid_characters(), **kwargs)

        self.auras.update(auras)

    def tribes_here(self, char: 'Character') -> set:
        """The tribes that `char`, a card not on the board yet, has on this side: its own, changed by the side's tribe
        auras (The World Tree makes it all types, Cursed Throne a Royal a Monster). It is not changed itself."""
        tribes = set(char.tribes)
        try:
            for aura in sorted((aura for aura in self.auras if aura.tribe_shift is not None),
                               key=lambda aura: (aura.priority, -aura.seq), reverse=True):
                if aura._lambda(char):
                    aura.tribe_shift(char.tribes)
            return set(char.tribes)
        finally:
            char.tribes.clear()
            char.tribes.update(tribes)

    def aura_stats_in_hand(self, char: 'Character') -> tuple:
        """
        (attack, health) that this side's own auras have in the stats `char`, a card waiting in the hand, was shown
        with in the shop. It is judged as it would be on arrival (`spawn`): by what it is under this side's tribe
        auras (The World Tree makes it Good, so Fairy Godmother's +2/+2 is for it too).
        What the other side's treasures lend (Eye of Ares: "BOTH player's characters") begins with the fight: it is
        in the stats of the starting board, but not in stats shown in the shop.
        """
        tribes = set(char.tribes)
        try:
            here = self.tribes_here(char)
            char.tribes.clear()
            char.tribes.update(here)
            attack = health = 0
            for aura in self.auras:
                if aura.source.player is not self:
                    continue
                lent = aura.stats_in_hand(char)
                attack, health = attack + lent[0], health + lent[1]
        finally:
            char.tribes.clear()
            char.tribes.update(tribes)
        return attack, health

    def work_out_own_stats(self, char: 'Character'):
        """
        Takes from a card in the hand the stats this side's auras (and its own aura) lend it there: what the game shows
        of it is what it would have if it joined that board. The card does not keep them: it is lent whatever the board
        lends then when it arrives (`spawn`). For a Time Flies in the hand the log showed 5/5, the card came out 2/2 and became 5/5 as it
        arrived, under Moonsong Horn and Fairy Godmother (Player.log 2026-12-16, rounds 14 and 15; Player-prev.log
        2026-12-09: 3/3 in the hand under a +1/+1 treasure, 2/2 on arrival, 3/3 after). It counts as one more
        character for an aura that counts them: under Monkey's Paw ("if you started with fewer than 7") a hand card
        shows the +5/+5 with 5 characters on the board and not with 6, when those 6 have it (TO-043).
        """
        slot, char.position = char.position, 0  # (it stands nowhere: Sting's "first character" is not for it)
        try:
            lent_attack, lent_health = self.aura_stats_in_hand(char)
        finally:
            char.position = slot
        own_attack, own_health = char.own_aura_stats()
        char._base_attack = max(char._base_attack - lent_attack - own_attack, 0)
        char._base_health = max(char._base_health - lent_health - own_health, 1)

    # The tribes that have an "everywhere" effect, and what one step of it gives a card: (attack, health). The
    # Chupacabra's Slay gives all your Monsters everywhere +1 Attack (golden +2); Puff Puff's and Baby Puff Puff's Last
    # Breath give all your Puff Puffs everywhere +1/+1 (golden +2/+2). A bonus of a tribe is always a whole number of
    # steps (the tracker learns one only in that shape).
    EVERYWHERE_STEPS = {utils.Tribe.MONSTER: (1, 0), utils.Tribe.PUFF_PUFF: (1, 1)}

    def everywhere_stats(self, char: 'Character') -> tuple:
        """
        (attack, health) that `char`, a new card, gets from this player's "everywhere" effects ("Give all
        your Monsters everywhere +1 Attack permanently"). The game keeps them on the player: they stay when the card
        that gave them is gone, and every card of the tribe the player gets later comes with them, a Mirror Mirror
        copy included (a 1/1 plain copy of a Monster came out 7/1, and 17/1 with Boom Hilda's +10, six Chupacabra slays
        after the Chupacabra had left the board: Player.log 2026-12-10, rounds 16 and 17). Not doubled for a golden
        card, as the effect itself isn't (hypothesis). `Character.new` adds it.
        The card's tribes are those it has on this side: beside The World Tree any new card is a Puff Puff too (copies
        of a Baby Bear and a Doombreath came out 2/2 bigger, and 4/4 a round later, after two more Puff Puffs' Last
        Breaths: 2026-12-22, rounds 17 and 18).
        """
        attack = health = 0
        for tribe in self.tribes_here(char) if self.everywhere else ():
            bonus_attack, bonus_health = self.everywhere.get(tribe, (0, 0))
            attack, health = attack + bonus_attack, health + bonus_health
        return attack, health

    def grow_everywhere(self, tribe: 'utils.Tribe', attack: int = 0, health: int = 0):
        """An "everywhere" effect: the cards of `tribe` this player gets from now on get this much more."""
        bonus_attack, bonus_health = self.everywhere.get(tribe, (0, 0))
        self.everywhere[tribe] = (bonus_attack + attack, bonus_health + health)

    def prepare_combat(self):
        self.opponent = None
        self.starting_board = copy(self.__characters)
        self.starting_hand = list(self.hand)
        self.stateful_effects = {}
        self._attack_slot = None
        self.graveyard = []
        self._last_attacker = None
        self.attacked_characters = set()
        self.bonus_attacks = []
        self.combat_records = []
        self.completed_quests = []
        self.available_quests = set([char.id for char in self.valid_characters() if char.quest_counter > 0])

        for spl in self.spells:
            if spl in utils.START_OF_FIGHT_SPELLS and not spell_registry[spl].acts_in_the_shop:
                self.register(CastSpellOnStart, spell=spl, source=self, priority=spell_registry[spl].priority)
        for treasure in self.treasures:
            treasure.register_start_spells()

    def resolve_combat(self):
        self.opponent = None
        self.stateful_effects = {}
        self._attack_slot = None
        self.graveyard = []
        self._last_attacker = None

        if 'OnSetup' in self._events:
            self._events.pop('OnSetup')

        for kind in ('OnStart', 'OnStartAttack'):
            self._events.pop(kind, None)

    def get_attack_slot(self) -> (int, None):
        """
        The slot this side attacks from on its turn (TO-036), or None if no character can attack.

        The game keeps the slot of the side's last attacker. If that character (or what it was transformed into:
        `transform` hands on `has_attacked`) still stands there, the turn moves on to the next slot. If it doesn't,
        because it died, the search starts at that slot, so a character summoned into it since (a Last Breath's
        token, a Captain Croc's swallowed character, a Phoenix Feather's return) attacks next, however many times
        that happens in a row. From there the first character with Attack above 0 attacks, wrapping past slot 7.
        There is no cap on repeats from one slot: the fight's turn limit (`combat._fight`) is what ends a fight that
        never would.
        """
        if self._attack_slot is None:
            self._attack_slot = 1
        else:
            occupant = self.characters.get(self._attack_slot)
            if occupant is not None and occupant.has_attacked:
                occupant.has_attacked = False
                self._attack_slot = self._attack_slot % 7 + 1
            if self._last_attacker is not None:
                self._last_attacker.has_attacked = False

        for _ in range(7):
            character = self.characters.get(self._attack_slot)
            if character is not None and character.attack > 0:
                self._last_attacker = character
                character.has_attacked = True
                return self._attack_slot
            self._attack_slot = self._attack_slot % 7 + 1

        return None

    def spawn(self, character: 'Character', position: int):
        if logger.isEnabledFor(logging.INFO):
            logger.info(f'Spawning {character.pretty_print()} in {position} position')

        # all my spawning homies hate temporary events
        for action in character._action_history:
            if action.temp:
                action.roll_back(character)

        self.__characters[position] = character
        character.position = position

        # Apply existing buffs
        # (Banner of Command: the back row supports the whole front row, and only the front row. A Statue that Medusa
        # made of a back row Lady of the Lake got the other Lady's support.)
        if self.banner_of_command:
            support_positions = (5, 6, 7) if position in (1, 2, 3, 4) else ()
        else:
            support_positions = utils.get_behind_targets(position)
        support_units = self.valid_characters(_lambda=lambda char: (char.position in support_positions and char.support))
        support_buffs = set([char.support for char in support_units])
        # (What the character is comes first: the auras that change tribes (Beauty, Crown of Atlas, The World Tree),
        # so that a support or aura for a tribe sees what it now is, as at the setup, where every aura comes before
        # the supports. A Neutral character arriving under Beauty is Good and Evil for the Good Witch's support.)
        for buff in sorted(self.auras | support_buffs, key=lambda b: (b.tribe_shift is not None, b.priority, -b.seq),
                           reverse=True):
            buff.execute(character)

        # Apply new support buffs
        if character.support and character.position in (5, 6, 7):
            pos_ls = utils.get_support_targets(position, self.banner_of_command)
            character.support.execute(*self.valid_characters(_lambda=lambda char: char.position in pos_ls))

        # Apply new auras
        if character.aura:
            try:
                self.auras.update(set(character.aura))
            except TypeError:
                self.auras.add(character.aura)
            character.aura.execute(*self.valid_characters())

        self.reevaluate_auras()
        character.left_board = False  # (a Phoenix Feather brings back the same character)
        # Arriving isn't dying. Taking a returning character's temporary effects off on its way in can take its Health
        # to 0 for a moment, and that marked it dead (Action._clear) even though its side's auras, applied just above,
        # give the Health back: a Phoenix-returned Echowood whose only Health was Moonsong Horn's +1 stood on the board
        # "dead" and was swept off at the next resolve (shared log 0e4ee183 sd88f fight 14: the game kept it at 141/1).
        if character.health > 0:
            character.dead = False
        character('OnSpawn')

        return character

    def despawn(self, *characters: 'Character', **kwargs):
        kill = kwargs.get('kill', True)

        if kill:  # (characters that die: see die_together)
            die_together(characters, **kwargs)
            return

        # Only transforms take a character off the board without killing it
        for char in characters:
            self.leave_board(char, **kwargs)
        for char in characters:
            self.drop_effects(char)

    def leave_board(self, char: 'Character', hold_slot=False, **kwargs):
        """Takes a character off the board (to the graveyard unless kill=False). Its abilities stay until drop_effects.
        hold_slot: it still stands in its slot (nothing can be summoned there) until release_slot."""
        kill = kwargs.get('kill', True)
        if logger.isEnabledFor(logging.INFO):
            logger.info(f'Despawning {char.pretty_print()}')
        if not hold_slot:
            self.release_slot(char)

        char.left_board = True
        if kill:
            self.graveyard.append(char)
            if self.observer is not None:
                self.observer('death', character=char)
            if logger.isEnabledFor(logging.INFO):
                logger.info(f'{char.pretty_print()} died')

        char('Despawn', **kwargs)

    def release_slot(self, char: 'Character'):
        position = char.position
        if self.__characters.get(position) is char:  # (not whatever has since been summoned into its slot)
            self.__characters[position] = None

    def drop_effects(self, char: 'Character'):
        """Ends the support and aura of a character that has left the board."""
        if char.support:
            char.support.roll_back()

        if char.aura:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f'{self.id} Auras for spawning is {self.auras}')

            try:
                self.auras -= set(char.aura)
            except TypeError:
                try:
                    self.auras.remove(char.aura)
                except KeyError:
                    pass

            char.aura.roll_back()

        self.reevaluate_auras()

    def is_on_board(self, character) -> bool:
        return self.__characters.get(character.position) is character

    @property
    def characters(self) -> typing.Dict[int, 'Character']:
        return dict(self.__characters)

    def summon_from_different_locations(self, characters: typing.List['Character'], *args, **kwargs) -> typing.List['Character']:
        '''Pumpkin King spawns each evil unit at the location a prior one died. This means that we need to be
        able to summon from multiple points at once before running the onsummon stack. This may be useful
        for other things too'''

        final_summoned_characters = []
        pos2char = defaultdict(list)
        for char in characters:
            pos2char[char.position].append(char)

        for pos, char_ls in pos2char.items():
            final_summoned_characters.extend(self.summon(pos, char_ls, onsummon=False))

        stack = self('OnSummon', summoned_characters=final_summoned_characters)

        return final_summoned_characters

    def summon(self, pos: int, characters: typing.List['Character'], onsummon: bool = True, returned: bool = False,
               gift: typing.Callable[['Character'], None] = None, *args, **kwargs) -> typing.List['Character']:
        """
        Summons `characters`, each into the first free slot around `pos`, while there is room.
        `gift(character)`: the stats the summoner gives what it summons (Wombats in Disguise's and Tweedle Dee's "...
        and give it my Attack and Health"). A gift is a bonus gained, not the new card's own stats, so whoever reacts
        to bonuses on this board sees it: Echowood gains it too (TO-046). It is there before anything reacts to the
        summon (Reduplicator copies it, Shoulder Faeries keeps it).
        """
        summoned_characters = []
        spawn_order = utils.get_spawn_positions(pos)
        for char in characters:
            pos = next((pos for pos in spawn_order if self.__characters.get(pos) is None), None)
            if pos is None:
                break

            summoned_characters.append(self.spawn(char, pos))
            # Transforms also spawn, but they are not summons
            self.combat_records.append(Record(target=char, reason=ActionReason.SUMMON))
            if self.observer is not None:
                self.observer('summon', character=char)
            if gift is not None:
                gift(char)

        # The player handles on-summon effects
        if onsummon:
            stack = self('OnSummon', summoned_characters=summoned_characters,
                         returned_characters=summoned_characters if returned else ())

        return summoned_characters

    @property
    def has_room(self) -> bool:
        """Whether a slot is free on this board, so that a summon would arrive."""
        return not all(self.__characters.values())

    def summon_random(self, pos: int, pool, golden: bool = False, gift=None):
        """
        Summons a character picked at random from `pool` (Trojan Donkey, Pumpkin King, Wombats in Disguise), around slot
        `pos`, if there is room; otherwise nothing happens and nothing is picked (a pick for a summon that found no room
        took the card that a replay had steered the next summon to). `gift`: see `summon`. Returns the summoned
        character, or None.
        """
        if not pool or not self.has_room:
            return None
        character = self.rng.choice(pool).new(player=self, position=pos, golden=golden)
        return character if self.summon(pos, [character], gift=gift) else None

    def can_transform(self, old: 'Character') -> bool:
        """Whether `old` is still there to be transformed: not dead, not gone from its slot."""
        return not old.dead and self.is_on_board(old)

    def transform(self, old: ('Character', int), character: 'Character', *args, **kwargs):
        """
        Turns `old` into `character` in its slot (Polywoggle, Medusa, Pigomorph), unless `old` is no longer there: it
        died, or was transformed already, and a summon may have taken its slot since (a Polywoggle that died in its
        trade with a Last Breath's Sheep in its slot). Whatever stands in the slot now is not what was meant.
        A card that picks at random what to turn into asks can_transform first, so a pick isn't wasted.
        The new character has its own abilities, not the old one's, but it is still the same starting character: what
        watches those (Mirror Mirror) goes on watching it (Event.kept_through_transform).
        """
        if isinstance(old, int):  # (a slot, as it used to be given: whoever is in it)
            old = self.__characters.get(old)
            if old is None:
                return
        if not self.can_transform(old):
            return
        character.has_attacked = old.has_attacked
        self.despawn(old, kill=False)
        self.spawn(character, old.position)
        old.hand_over_events(character)
        if self.observer is not None:
            self.observer('transform', old=old, new=character)

    def valid_characters(self, _lambda: typing.Callable[[Character], bool] = None) -> typing.List['Character']:
        """
        The characters on the board that are alive, left to right, optionally filtered by `_lambda`
        """
        # NOTE: this assumes that a dead thing can NEVER be targeted
        alive = [char for char in self.__characters.values() if char is not None and not char.dead and char.health > 0]
        return alive if _lambda is None else [char for char in alive if _lambda(char)]

    def cast_spell(self, spell_id: str, trigger_onspell: bool = True):
        spell = spell_registry[spell_id]
        if spell is None:
            return

        target = None
        if spell.targeted:
            valid_targets = self.valid_characters(_lambda=spell.filter)
            if valid_targets:
                target = self.rng.choice(valid_targets)

        if spell.targeted and target is None:
            return

        if self.observer is not None:
            self.observer('spell', player=self, spell=spell_id, target=target)

        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f'{self.id} casting {spell}')

        stack = None
        if trigger_onspell:  # for spells in the passed-in list of spells cast, do not increment
            if self._spells_cast is None:
                self._spells_cast = 0
            self._spells_cast += 1

            stack = self('OnSpellCast', caster=self, spell=spell, target=target)

        spell(self).cast(target=target)

    def to_state(self):
        # Need to case the tribes from enum to their strings
        treasures = [key for key, value in self.treasures.items() for treasure in value ]

        characters = [
            {
                'position': slot,
                'id': character.id,
                'attack': character.attack,
                'health': character.health,
                'golden': character.golden,
                'cost': character.cost,
                'tribes': [tribe.name.lower() for tribe in character.tribes],
            }
            for slot, character in self.__characters.items()
            if character is not None
        ]
        hero = self.hero_id
        spells = list(self.spells)
        hand = [
            {
                'slot': 0,
                'id': character.id,
                'attack': character.attack,
                'health': character.health,
                'golden': character.golden,
                'cost': character.cost,
                'tribes': [tribe.name.lower() for tribe in character.tribes],
                'own_stats': True,  # (a card in the hand has what it has by itself: work_out_own_stats)
            }
            for character in self.hand
        ]

        return {
            'characters': characters,
            'treasures': treasures,
            'hero': hero,
            'spells': spells,
            'hand': hand,
            'level': self.level,
            **({'knocked_out': True} if self.knocked_out else {}),
            **({'health': self.health} if self.health is not None else {}),
        }
