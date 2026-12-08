from sbbbattlesim.characters import Character


class CharacterType(Character):
    """What a golden Medusa turns a character into (0/3)."""
    display_name = 'Golden Statue'

    _attack = 0
    _health = 3
    _level = 1
    _tribes = set()
