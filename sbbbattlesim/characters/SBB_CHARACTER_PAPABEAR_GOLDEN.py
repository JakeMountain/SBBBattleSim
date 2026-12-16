from sbbbattlesim.characters.SBB_CHARACTER_PAPABEAR import CharacterType as PapaBear


class CharacterType(PapaBear):
    """
    The card data's "Papa Bear" with golden stats, a Regular card: what a golden Baby Bear summons. 8/8, not Upgraded,
    "Last Breath: Summon a 12/12 Mama Bear". Never in the shop or in a random summon (level 1).
    An Upgraded one (GOLDEN_SBB_CHARACTER_PAPABEAR_GOLDEN, 16/16, "Summon a 24/24 Mama Bear") has never been seen in
    a log; the only 24/24 Mama in the card data is golden, so it is made golden (hypothesis).
    """
    _attack = 8
    _health = 8

    _mama = {False: ('SBB_CHARACTER_MAMABEAR_GOLDEN', False), True: ('SBB_CHARACTER_MAMABEAR_GOLDEN', True)}
