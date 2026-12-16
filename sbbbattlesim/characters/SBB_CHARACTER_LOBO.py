from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnAttackAndKill
from sbbbattlesim.utils import Tribe


class SouthernSirenSlay(OnAttackAndKill):
    slay = True
    before_deaths = False  # (its copy takes the slot of the Siren that died with its victim)

    def handle(self, killed_character, *args, **kwargs):
        if not killed_character:
            return

        modifier = 2 if self.manager.golden else 1
        # The copy is the character without what its own side was lending it: auras (Crown of Atlas' +1/+1 and its
        # turning Animals Good, a hero's +5/+5) and supports. The summoner's side then gives the copy its own.
        # Below zero they stay below zero (the game shows 0 Attack and 1 Health) and the new side's bonuses add to
        # that: a Shrivelled golden Cupid, own Attack -10, came out 0/20 and was still 0 Attack after +9 (game.log
        # 2026-12-14 fight 11); a golden Medusa, own Health 1 - 3 = -2, came out 19/1 and went to 19/4 with +6
        # Health (shared game, round 16).
        attack, health, tribes = killed_character.own_stats()
        attack = attack * killed_character.attack_multiplier
        chars = [
            character_registry[killed_character.id](
                self.manager.player, self.manager.position,
                attack, health,
                golden=killed_character.golden,
                tribes=tribes,
                cost=killed_character.cost
            )
            for _ in range(modifier)
        ]

        for char in self.manager.player.summon(self.manager.position, chars):
            # With nothing on top it is a 1 Health character, as the game shows it (hypothesis: no log has had a
            # copy left below 1 Health after its new side's bonuses).
            if char.health < 1 and not char.dead:
                char._base_health += 1 - char.health


class CharacterType(Character):
    display_name = 'Southern Siren'

    _attack = 10
    _health = 10
    _level = 5
    _tribes = {Tribe.EVIL, Tribe.MONSTER}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(SouthernSirenSlay)
