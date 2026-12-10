from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnAttackAndKill
from sbbbattlesim.utils import Tribe


class SouthernSirenSlay(OnAttackAndKill):
    slay = True

    def handle(self, killed_character, *args, **kwargs):
        if not killed_character:
            return

        modifier = 2 if self.manager.golden else 1
        # The copy is the character without what its own side was lending it: auras (Crown of Atlas' +1/+1 and its
        # turning Animals Good) and supports. The summoner's side then gives the copy its own.
        attack, health, tribes = killed_character.own_stats()
        attack = max(attack, 0) * killed_character.attack_multiplier
        health = max(health, 1)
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

        self.manager.player.summon(self.manager.position, chars)


class CharacterType(Character):
    display_name = 'Southern Siren'

    _attack = 10
    _health = 10
    _level = 5
    _tribes = {Tribe.EVIL, Tribe.MONSTER}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(SouthernSirenSlay)
