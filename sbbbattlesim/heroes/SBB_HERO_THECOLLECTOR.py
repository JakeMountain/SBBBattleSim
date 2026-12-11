from sbbbattlesim.heroes import Hero


class HeroType(Hero):
    """Celestial Tiger (SBB_HERO_THECOLLECTOR): "Double the abilities of your level 2 and 3 treasures."

    Its own player's treasures only, everything each one does (Treasure.times). No treasure is level 1, so "level 3 or
    less" is the same set. A knocked-out player's ghost fights without it (Player.knocked_out, TO-037).
    """
    display_name = 'Celestial Tiger'
    doubles_treasures_up_to_level = 3
