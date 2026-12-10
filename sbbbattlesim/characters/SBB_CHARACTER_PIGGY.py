from sbbbattlesim.characters import Character
from sbbbattlesim.utils import Tribe


class CharacterType(Character):
    display_name = 'Big Pig'

    _attack = 3
    _health = 3
    _level = 1
    _tribes = {Tribe.EVIL, Tribe.ANIMAL}
