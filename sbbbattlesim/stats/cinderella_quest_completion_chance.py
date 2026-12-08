import typing

from sbbbattlesim.player import Player
from sbbbattlesim.stats import StatBase


import importlib
CinderellaOnSpellCast = importlib.import_module('sbbbattlesim.characters.SBB_CHARACTER_CINDER-ELLA').CinderellaOnSpellCast


class StatType(StatBase):
    display_name = 'Cinderella Quest Progress'
    display_format = '{}'
    unit_ids = ('SBB_CHARACTER_CINDER-ELLA',)

    quest = True

    @staticmethod
    def calculate(player: Player) -> int:
        return sum(
            1 for record in player.combat_records
            if isinstance(record.event, CinderellaOnSpellCast)
        )

    @staticmethod
    def merge(stats: typing.List[typing.Union[str, int, float]]):
        # spells cast towards the quest per brawl, on average (it was multiplied by 100 like a percentage)
        return round(sum(stats) / len(stats), 1)
