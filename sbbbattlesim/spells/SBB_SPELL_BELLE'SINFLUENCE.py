from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.spells import Spell
from sbbbattlesim.utils import Tribe


class SpellType(Spell):
    display_name = '''Beauty's Influence'''
    _level = 3
    cost = 1
    targeted = True


    def cast(self, target: 'Character' = None, *args, **kwargs):
        Buff(reason=ActionReason.BEAUTYS_INFLUENCE, source=self, targets=[target],
             health=4, attack=0, temp=False, permanent=True, *args, **kwargs).resolve()

        # (what the character is by itself: its side's tribe auras stay on top, so under Beauty it is still Evil)
        target.change_own_tribes(add=[Tribe.GOOD], remove=[Tribe.EVIL])

    @classmethod
    def filter(cls, char):
        return Tribe.EVIL in char.tribes  # (under Beauty every character is Evil, so any of them)
