from sbbbattlesim.characters import Character


class CharacterType(Character):
    """What Medusa turns a character into (0/6). Registered so that Medusa can tell a Statue apart: as an unknown
    card it had no id, and every Medusa attack on a Statue made a fresh one with full health."""
    display_name = 'Statue'

    _attack = 0
    _health = 6
    _level = 1
    _tribes = set()
