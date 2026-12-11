from sbbbattlesim.action import ActionReason, Buff

from sbbbattlesim.events import OnBuff

from sbbbattlesim.characters import Character

from sbbbattlesim.utils import Tribe


class BurningTreeOnBuff(OnBuff):
    """
    "Bonuses to my Attack also add to my Health" (golden: double). What a bonus is: `OnBuff.bonuses`. The Health lasts
    as long as the Attack bonus that gave it: when a Support's or an aura's Attack ends, the Health it added ends too,
    and a damaged Burn Beard keeps its current health unless that is above the new max (`takes_back`). In shared game
    logs a Burn Beard went from 32/50 to 28/46 when the Sporko (+4 Attack Support) behind it died, and a damaged one
    from 110/111 (max 126) to 106/111 (max 122). A debuff to its Attack takes no Health.
    """
    def handle(self, reason, stack, attack, health, takes_back=False, *args, **kwargs):
        if reason in [ActionReason.BURNING_TREE_BUFF]:
            return
        attack_bonus, _ = self.bonuses(attack, health, takes_back)
        if attack_bonus == 0:
            return
        golden_multiplier = 2 if self.source.golden else 1
        Buff(reason=ActionReason.BURNING_TREE_BUFF, source=self.source, targets=[self.source],
             health=attack_bonus * golden_multiplier, takes_back=takes_back, stack=stack).resolve()


class CharacterType(Character):
    display_name = 'Burn Beard'

    _attack = 4
    _health = 20
    _level = 6
    _tribes = {Tribe.EVIL, Tribe.TREANT}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.register(BurningTreeOnBuff, priority=9999)
