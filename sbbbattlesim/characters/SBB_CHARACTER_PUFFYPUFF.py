from sbbbattlesim.action import Buff, ActionReason
from sbbbattlesim.characters import Character
from sbbbattlesim.events import OnDeath
from sbbbattlesim.utils import Tribe


class PuffPuffDeath(OnDeath):
    """
    Last Breath: give all your Puff Puffs everywhere +1/+1 permanently (golden +2/+2). The ones on the board get it
    now; the ones the player gets later (a Mirror Mirror copy, a random summon, the shop) come with it
    (`Player.everywhere_stats`). "Puff Puffs" is the tribe, so Puff Puff's and Baby Puff Puff's (Puffy) grow the same
    bonus (card text; no fight with both has been seen).
    """
    last_breath = True

    def handle(self, stack, *args, **kwargs):
        buff = 2 if self.source.golden else 1
        player = self.manager.player
        puffpuffs = player.valid_characters(_lambda=lambda char: Tribe.PUFF_PUFF in char.tribes)
        Buff(reason=ActionReason.PUFF_PUFF_BUFF, source=self.source, attack=buff, health=buff,
             permanent=True, stack=stack).execute(*puffpuffs)
        player.grow_everywhere(Tribe.PUFF_PUFF, attack=buff, health=buff)


class CharacterType(Character):
    display_name = 'Baby Puff Puff'
    last_breath = True

    _attack = 1
    _health = 1
    _level = 2
    _tribes = {Tribe.GOOD, Tribe.PUFF_PUFF}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(PuffPuffDeath)
