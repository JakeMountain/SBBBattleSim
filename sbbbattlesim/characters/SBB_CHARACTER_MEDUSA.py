import logging

from sbbbattlesim.characters import Character
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.events import OnPreAttack
from sbbbattlesim.utils import Tribe

logger = logging.getLogger(__name__)

STATUE_ID = 'SBB_CHARACTER_STATUE'
GOLDEN_STATUE_ID = 'SBB_CHARACTER_GOLDENSTATUE'


class MedusaOnPreAttack(OnPreAttack):
    def handle(self, defend_position, defend_player, *args, **kwargs):
        defend_character = defend_player.characters[defend_position]

        if defend_character.id not in (STATUE_ID, GOLDEN_STATUE_ID):
            statue_id = GOLDEN_STATUE_ID if self.manager.golden else STATUE_ID
            new_statue = character_registry[statue_id](
                # the defender's: it was Medusa's player, so when the Statue died that player despawned whatever
                # stood in the same slot on their own side (often the Medusa)
                defend_character.player,
                defend_character.position,
                0,
                3 if self.manager.golden else 6,
                golden=False,
                keywords=[], tribes=[], cost=1
            )
            defend_character.player.transform(
                defend_character.position, new_statue
            )


class CharacterType(Character):
    display_name = 'Medusa'

    _attack = 3
    _health = 3
    _level = 4
    _tribes = {Tribe.EVIL, Tribe.MONSTER}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.register(MedusaOnPreAttack)
