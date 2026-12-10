from sbbbattlesim.action import Aura, Support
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
        lent = [action for action in killed_character._action_history
                if isinstance(action, (Aura, Support)) and killed_character in action._char_buffer]
        attack = max(killed_character._base_attack - sum(action.attack for action in lent), 0) \
            * killed_character.attack_multiplier
        health = max(killed_character.max_health - sum(action.health for action in lent), 1)
        shifted = any(action._action for action in lent)
        tribes = killed_character._tribes if shifted else killed_character.tribes
        chars = [
            character_registry[killed_character.id](
                self.manager.player, self.manager.position,
                attack, health,
                golden=killed_character.golden,
                tribes=set(tribes),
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
