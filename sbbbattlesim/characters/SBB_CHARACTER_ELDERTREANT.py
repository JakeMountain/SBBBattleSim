from sbbbattlesim import utils
from sbbbattlesim.action import Support
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnStart
from sbbbattlesim.start_of_brawl import StartOfBrawl
from sbbbattlesim.utils import Tribe


class HeartWoodOnStart(OnStart):
    """
    "Treant Support: At the start of each brawl, +2/+2 permanently." A Support like any other (Horn of Olympus makes the
    back row support the front row, and it does nothing from the front row), except that it gives its stats once, as
    the brawl starts, and they stay when it leaves. Pup the Magic Dragon's +2/+1 isn't added to them (a played fight:
    +2/+2 under Pup; see action.Support). Evil Eye and Empress Pea multiply them: hypothesis (card text, no log).
    """
    def handle(self, stack, *args, **kwargs):
        heartwood = self.source
        if heartwood.position not in (5, 6, 7):
            return
        stat_change = 4 if heartwood.golden else 2
        player = heartwood.player
        targets = utils.get_support_targets(heartwood.position, horn=player.banner_of_command)
        Support(source=heartwood, attack=stat_change, health=stat_change, permanent=True,
                targets=player.valid_characters(_lambda=lambda char: char.position in targets
                                                and Tribe.TREANT in char.tribes),
                stack=stack).resolve()


class CharacterType(Character):
    display_name = 'Heartwood Elder'
    # (Character.__init__ sets the instance's `support` to None: the Support object is made when the brawl starts)
    support = True

    _attack = 5
    _health = 7
    _level = 4
    _tribes = {Tribe.GOOD, Tribe.TREANT}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.player.register(HeartWoodOnStart, priority=StartOfBrawl.HEARTWOOD_ELDER, source=self, board_only=True)
