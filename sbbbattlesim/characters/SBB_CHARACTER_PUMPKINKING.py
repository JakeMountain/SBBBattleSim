import logging

from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)


class PumpkinKingOnDeath(OnDeath):
    """
    "For each of your dead Evil characters, summon a random lower level Evil character": one level lower (a Cat for
    level 1 and 2), golden if I am. As the logs show it (two Last Breaths, fights 60 and 61 of a saved log):
    - I count myself, and my own summon comes first (alone in the graveyard: a level 5 in my slot);
    - then those that died in my slot before me, then the others, each in the order they died, and each summoned where
      it died (the usual spawn order from its slot). My slot's come first: a Croc that died there and gave me, or
      another character I took the slot of (12 Last Breaths in our logs and record files tell this from plain death
      order, and all have it so; slot by slot doesn't fit 4 others);
    - when more have died than there are free slots, the highest level ones are summoned (of the same level, those
      that died first). With 9 dead (levels 6, 5, 5, 4 and five 1s) and 6 free slots, the game summoned for the
      6, 5, 5, 4 and the first two 1s, not the first six to die. That is the only time the logs had more dead than
      room, so how it chooses is a reading of that one fight.
    """
    last_breath = True
    summons = True

    def handle(self, stack, reason, *args, **kwargs):
        player = self.manager.player
        dead = [char for char in player.graveyard if Tribe.EVIL in char.tribes and char is not self.manager]
        if Tribe.EVIL in self.manager.tribes:
            dead.insert(0, self.manager)
        room = min(7, sum(1 for char in player.characters.values() if char is None))
        if len(dead) > room:
            keep = set(sorted(dead, key=lambda char: -char._level)[:room])  # (stable: of a level, the first to die)
            dead = [char for char in dead if char in keep]

        dead.sort(key=lambda char: char.position != self.manager.position)  # (stable: my slot's, then the others)
        for char in dead:
            if char._level > 2:
                level = char._level - 1
                summon_choices = character_registry.pool(('PUMPKINKING', level), lambda cls: (
                    cls._level > 1 and cls._level == level and Tribe.EVIL in cls._tribes
                    and cls.id != "SBB_CHARACTER_PUMPKINKING"))
            else:
                summon_choices = [character_registry['SBB_CHARACTER_CAT']]
            player.summon_random(char.position, summon_choices, golden=self.manager.golden)


class CharacterType(Character):
    display_name = 'The Great Pumpkin'

    _attack = 10
    _health = 10
    _level = 6
    _tribes = {Tribe.EVIL, Tribe.MONSTER}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(PumpkinKingOnDeath)
