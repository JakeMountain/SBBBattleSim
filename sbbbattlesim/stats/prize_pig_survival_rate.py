import typing

from sbbbattlesim.player import Player
from sbbbattlesim.stats import StatBase


class StatType(StatBase):
    display_name = 'Prized Pig Survival'
    display_format = '{}%'
    unit_ids = ('SBB_CHARACTER_PRIZEDPIG',)

    @staticmethod
    def calculate(player: Player) -> int:
        # a chance: whether a Prized Pig survived (with two it went over 100%)
        return min(1, len(player.valid_characters(_lambda=lambda char: char.id == 'SBB_CHARACTER_PRIZEDPIG')))

    @staticmethod
    def merge(stats: typing.List[typing.Union[str, int, float]]):
        return round((sum(stats) / len(stats)) * 100, 3)
