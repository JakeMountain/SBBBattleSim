from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnAttackAndKill
from sbbbattlesim.utils import Tribe


class PolyWoggleSlay(OnAttackAndKill):
    recorded = True  # read by a stat
    slay = True
    before_deaths = False  # (it transforms into the slot, which has to be free of the dead first)

    def handle(self, killed_character, stack, *args, **kwargs):
        if not self.manager.player.can_transform(self.manager):
            return  # (one that died in the trade doesn't transform, in the log; its slot may hold a summon by now)
        golden_promotion = (2 if self.source.golden else 1)
        level = min(self.manager.player.level + golden_promotion, 6)
        valid_chars = character_registry.pool(('POLYWOGGLE', level), lambda char: char._level == level)
        if valid_chars:
            char = self.manager.player.rng.choice(valid_chars)
            # The new character keeps what Polywoggle itself had gained, not what auras and supports lent it (in the
            # game, a 4/4 under Cloak of the Assassin became a plain 4/8 Riverwish Mermaid). Its tribes are the new
            # card's own (it is another card; what the board lends is lent again on arrival), so the tribes half of
            # own_stats isn't used. See Character.own_stats for what each copy or transform takes.
            own_attack, own_health, _ = self.manager.own_stats()
            base = 2 if self.manager.golden else 1

            new_char = char(
                attack=char._attack + max(0, own_attack - base),
                health=char._health + max(0, own_health - base),
                golden=self.manager.golden,
                position=self.manager.position,
                player=self.manager.player,
                tribes=char._tribes,
                cost=char._level,
            )
            self.manager.player.transform(self.manager, new_char)


class CharacterType(Character):
    display_name = 'Polywoggle'

    _attack = 1
    _health = 1
    _level = 2
    _tribes = {Tribe.ANIMAL}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(PolyWoggleSlay)
