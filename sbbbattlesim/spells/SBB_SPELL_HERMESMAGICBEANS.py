from sbbbattlesim.spells import Spell


class SpellType(Spell):
    """You attack first this brawl. It's cast in the shop and is on the fight board's spell slot; the effect is in
    combat.who_goes_first, so casting it during a fight does nothing."""
    display_name = '''Hermes' Magic Beans'''
    _level = 4
    cost = 0
    attacks_first = True

    def cast(self, target: 'Character' = None, *args, **kwargs):
        pass
