"""
The order of everything that happens at the start of a brawl, in one place.

A fight begins with three phases (combat.fight):

1. OnSetup: the board is counted and the auras that need the whole board are put in place (`Setup`).
2. OnStart: the start-of-brawl effects (`StartOfBrawl`). Higher plays first. Effects in the same band play in the order
   they were created (see events.dispatch_key), except in a band of `RANDOM_ORDER`, where the game plays them in an
   order it picks at random each fight (the fight's rng picks the next one, so a replay can steer it).
3. OnStartAttack: bonus attacks at the start of brawl (Lightning Dragon). Not a band: it is a phase of its own, after
   every OnStart effect, because the logged fights show it last whatever came before it.

Every card, treasure, hero or spell that registers an OnSetup or OnStart event takes its priority from here, never a
bare number, and tests/test_start_of_brawl_order.py checks that each one does. To add a start-of-brawl card, pick the
band it belongs to (or add one, with its evidence) and document it here.

Evidence (docs/combat-trigger-order.md, TO-007, TO-020, TO-030): the logs of the played fights show these pairs in
this order, with no counterexample, and none of the bands below contradicts them:

    Ivory Owl before a spell (Smite)                          1 fight
    Lordy before a spell (Lightning Bolt)                     1 fight
    King Arthur, Heartwood, Ivory Owl, Lordy before Robin Wood and the Helm of the Ugly Gosling, and those two before
    the Round Table                                           every logged fight (TO-007)
    Robin Wood and the Helm: either may play first            the same player's: Robin first 8 times, Helm 4 (TO-007)
    Robin Wood before Jack's Jumping Beans                    1 fight
    Helm before a spell (Lightning Bolt)                      1 fight
    Jack's Jumping Beans before a spell (Lightning Bolt)      1 fight (the same band: their order is the order they
                                                              were created in)
    Everything above, and Falling Stars, Earthquake, Smite and Lightning Bolt, before a Lightning Dragon's bonus attack
                                                              11 fights

Every other ordering between two bands is a *hypothesis*: it is how the simulator has always played them (mostly the
original authors' knowledge of the game), and no logged fight has two such effects together.
"""
from enum import IntEnum


class Setup(IntEnum):
    """OnSetup: counting the board and putting auras in place, before anything at all has played."""

    # Dracula's Saber puts its on-death aura on the opponent before the other setup effects count anything.
    # Hypothesis: nothing logged depends on it (the other setup effects don't read what the Saber gives).
    SABER = 1000

    # Eye of Ares puts its aura on the opponent; Monkey's Paw (6 characters or fewer) and the Fallen Angel (3 evil, 3
    # good) count the board before anything is summoned or removed. Hypothesis: counts at the start of the fight.
    BOARD_COUNT = 100


    # Captain Croc works out the own stats of what it holds: the stats it was swallowed with, less what the side's
    # auras and its own aura gave it then (the side's auras now stand in for those). After the auras are in place.
    SWALLOWED = 50


class StartOfBrawl(IntEnum):
    """OnStart: the start-of-brawl effects, in the order they play (the first one is the highest)."""

    # The Storm King writes down the stats he had when the fight began, before anything buffs him: no
    # visible effect, so no log can show where it falls. It has to come first.
    SNAPSHOT = 9000

    # Ivory Owl: +2/+2 to your characters. Likely: before a spell, in one logged fight (the Owl's buff, then Smite).
    IVORY_OWL = 120

    # Heartwood Elder: its supported Treants. Likely: before Robin Wood and the Helm in every logged fight (TO-007).
    HEARTWOOD_ELDER = 100

    # Lordy: +2/+2 per Dwarf. Likely before spells: Lordy, then Lightning Bolt, in one logged fight.
    LORDY = 90

    # King Arthur: his golden Royals. Likely before the Helm: one logged fight. (No log has Arthur with Robin Wood.)
    KING_ARTHUR = 80

    # Ashwood Elm: its Health as Attack for your Treants. Hypothesis (original authors; no log shows its buff).
    ASHWOOD_ELM = 70

    # Robin Wood (-7 to the strongest enemy, +7 to your weakest) and the Helm of the Ugly Gosling (+10/+10 to your
    # weakest): one band, played in a random order (RANDOM_ORDER). The same player's golden Robin and Helm, kept from
    # fight to fight, played Robin first in 3 fights and the Helm first in 2, whatever their slots or who attacked
    # first; another player's two Robins played one before their Helm and one after; and the two players' Robins and
    # Helm interleave (TO-007). Both play after King Arthur, Heartwood, Lordy and Ivory Owl and before the Round Table,
    # Jack's Jumping Beans and the spells (every logged fight).
    ROBIN_WOOD_AND_HELM = 50

    # The Round Table: evens out Attack and Health. Likely: after Robin Wood and the Helm in every logged fight.
    ROUND_TABLE = 30

    # Poison Apple is the one spell that plays before the others. Hypothesis (original authors: "fix poison apple prio").
    POISON_APPLE = 20

    # The rest: the spells you start with and Deck of Many Things' random spells, Jack's Jumping Beans, Mirror Mirror
    # and Lancelot's quest count. Likely, spells after the Helm and Jack's Beans (see above). Among themselves they play in
    # the order they were created; no log shows what the order between, say, two spells is.
    ORDINARY = 0

    # Ring of Meteors: 1 damage to everything. Hypothesis: nothing logged has the Ring together with another start-of-brawl
    # effect. It plays after the spells and before the Lightning Dragon's attack (OnStartAttack).
    RING_OF_METEORS = -10


# The same, as a table for the docs and the tests: band -> (confidence, who is in it)
DOCUMENTED = {
    Setup.SABER: ('hypothesis', "Dracula's Saber"),
    Setup.BOARD_COUNT: ('hypothesis', "Eye of Ares, Monkey's Paw, Fallen Angel"),
    StartOfBrawl.SNAPSHOT: ('hypothesis', 'The Great and Powerful (Storm King)'),
    StartOfBrawl.IVORY_OWL: ('likely', 'Ivory Owl'),
    StartOfBrawl.HEARTWOOD_ELDER: ('likely', 'Heartwood Elder'),
    StartOfBrawl.LORDY: ('likely', 'Lordy'),
    StartOfBrawl.KING_ARTHUR: ('likely', 'King Arthur'),
    StartOfBrawl.ASHWOOD_ELM: ('hypothesis', 'Ashwood Elm'),
    StartOfBrawl.ROBIN_WOOD_AND_HELM: ('likely', 'Robin Wood and Helm of the Ugly Gosling, in a random order'),
    StartOfBrawl.ROUND_TABLE: ('likely', 'The Round Table'),
    StartOfBrawl.POISON_APPLE: ('hypothesis', 'Poison Apple'),
    StartOfBrawl.ORDINARY: ('likely', "spells, Deck of Many Things, Jack's Jumping Beans, Mirror Mirror, Lancelot"),
    StartOfBrawl.RING_OF_METEORS: ('hypothesis', 'Ring of Meteors'),
}


# Bands whose effects the game plays in an order of its own choosing, different from fight to fight with the same
# boards: the fight's rng picks which plays next (events.EventManager.get). Everywhere else a band plays in creation
# order.
RANDOM_ORDER = {'OnStart': frozenset({StartOfBrawl.ROBIN_WOOD_AND_HELM})}
