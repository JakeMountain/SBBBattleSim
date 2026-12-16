from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnSpawn
from sbbbattlesim.utils import Tribe

LOW_HEALTH = 20


class GingerbreadKnightOnSpawn(OnSpawn):
    def handle(self, stack, *args, **kwargs):
        if any(action.reason == ActionReason.GINGERBREAD_KNIGHT_BUFF for action in self.source._action_history):
            return  # (it had it already: a Phoenix Feather brings back the same character)
        attack, health = self.source.own_aura_stats()
        if attack or health:
            Buff(reason=ActionReason.GINGERBREAD_KNIGHT_BUFF, source=self.source, attack=attack, health=health,
                 *args, **kwargs).execute(self.source)


class CharacterType(Character):
    display_name = 'Gingerbread Knight'
    aura = True

    _attack = 7
    _health = 7
    _level = 4
    _tribes = {Tribe.GOOD, Tribe.ROYAL}

    def own_aura_stats(self, spells_cast=None):
        """
        "+7/+7 if you have 20 or less health" (golden +14/+14): its player's health as the fight starts
        (`Player.health`; none when not known, so no bonus). A board in the log already shows it; a Knight that
        arrives mid-fight gets it then (GingerbreadKnightOnSpawn): one that Wombats in Disguise summoned came out
        26/19 and was 40/33 after Geppetto's +7/+7, his and its own (a shared game's log, round 12).
        """
        health = self.player.health
        if health is None or health > LOW_HEALTH:
            return 0, 0
        bonus = 14 if self.golden else 7
        return bonus, bonus

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(GingerbreadKnightOnSpawn)
