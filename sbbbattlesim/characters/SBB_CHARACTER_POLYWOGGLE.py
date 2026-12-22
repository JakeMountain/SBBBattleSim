from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnAttackAndKill
from sbbbattlesim.utils import Tribe


class PolyWoggleSlay(OnAttackAndKill):
    recorded = True  # read by a stat
    slay = True

    def handle(self, killed_character, stack, *args, **kwargs):
        if not self.manager.player.can_transform(self.manager):
            return  # (one that died in the trade doesn't transform, in the log; its slot may hold a summon by now)
        # "a character that is one level higher than your hero"; golden: "an Upgraded character" (a golden one) of that
        # same level, not two higher. A golden Polywoggle of a level-4 player became a golden Baba Yaga (level 5),
        # and regular ones went from level 2 to 3, 3 to 4, 4 to 5 (Player.log 2026-12-09-b fight 25, and the corpus).
        level = min(self.manager.player.level + 1, 6)
        valid_chars = character_registry.pool(('POLYWOGGLE', level), lambda char: char._level == level)
        if valid_chars:
            char = self.manager.player.rng.choice(valid_chars)
            # The new character keeps what Polywoggle itself had gained, not what auras and supports lent it (in the
            # game, a 4/4 under Cloak of the Assassin became a plain 4/8 Riverwish Mermaid). Its tribes are the new
            # card's own (it is another card; what the board lends is lent again on arrival), so the tribes half of
            # own_stats isn't used. See Character.own_stats for what each copy or transform takes.
            # The new card starts from its own stats, doubled when golden: a golden Polywoggle with 12/8 of its own
            # (10/6 gained) became a 16/18 golden Baba Yaga, 6/12 + 10/6 (Player.log 2026-12-09-b fight 25).
            own_attack, own_health, _ = self.manager.own_stats()
            multiplier = 2 if self.manager.golden else 1
            base = multiplier  # (Polywoggle is a 1/1)

            new_char = char(
                attack=char._attack * multiplier + max(0, own_attack - base),
                health=char._health * multiplier + max(0, own_health - base),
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
