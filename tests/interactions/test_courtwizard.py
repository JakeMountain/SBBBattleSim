import pytest

from sbbbattlesim import fight
from sbbbattlesim.action import ActionReason
from sbbbattlesim.events import OnDeath
from sbbbattlesim.characters import registry as character_registry
from sbbbattlesim.utils import Tribe
from tests import make_character, make_player


@pytest.mark.parametrize('tribe', (Tribe.ROYAL, Tribe.DWARF))
def test_courtwizard(tribe):
    player = make_player(
        raw=True,
        characters=[
            make_character(position=1),
            make_character(position=2)
        ],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    enemy = make_player(
        raw=True,
        characters=[
            make_character(attack=10, position=1, tribes=[tribe]),
            make_character(id="SBB_CHARACTER_COURTWIZARD", position=5)
        ],
    )
    fight(player, enemy, limit=1)

    if tribe in [Tribe.ROYAL, Tribe.ROYAL]:
        assert player.characters[1] is None and player.characters[2] is None


def test_courtwizard_diesandproccs():
    '''If court wizard dies and procs, no error should thrown and it should not attack'''
    player = make_player(
        raw=True,
        characters=[
            make_character(id="SBB_CHARACTER_WRETCHEDMUMMY", position=1),
            make_character(position=2)
        ],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    enemy = make_player(
        raw=True,
        characters=[
            make_character(position=1, tribes=[Tribe.ROYAL]),
            make_character(id="SBB_CHARACTER_COURTWIZARD", position=5)
        ],
    )

    mummy = player.characters[1]
    assert mummy
    unit = player.characters[2]
    assert unit
    prince = enemy.characters[1]
    assert prince
    wizard = enemy.characters[5]
    assert wizard

    fight(player, enemy, limit=1)

    assert mummy.dead
    assert prince.dead
    assert wizard.dead
    assert not unit.dead

    wizardmummy = [
        r for r in wizard._action_history if r.reason == ActionReason.WRETCHED_MUMMY_EXPLOSION
    ]

    assert wizardmummy

def test_courtwizard_noattack_eveniftoken():
    '''This test makes sure that no nonsense occurs like a peep spawning sheep in the court wizar's location
    and then court wizard;'s buff making the sheep attack because the wizard is already dead'''
    player = make_player(
        raw=True,
        characters=[
            make_character(position=1),
            make_character(position=2, health=2)
        ],
        treasures=['''SBB_TREASURE_HERMES'BOOTS''']
    )
    enemy = make_player(
        raw=True,
        characters=[
            make_character(position=1, tribes=[Tribe.ROYAL]),
            make_character(id="SBB_CHARACTER_COURTWIZARD", position=6),
            make_character(id="SBB_CHARACTER_PRINCESSPEEP", position=5)
        ],
    )

    unit = player.characters[1]
    assert unit
    unit2 = player.characters[2]
    assert unit2
    prince = enemy.characters[1]
    assert prince
    wizard = enemy.characters[6]
    assert wizard
    peep = enemy.characters[5]
    assert peep

    class FakeOndeathFallingstars(OnDeath):
        last_breath = False
        def handle(self, *args, **kwargs):
            self.manager.player.cast_spell('SBB_SPELL_FALLINGSTARS')

    unit.register(FakeOndeathFallingstars, priority=9999)

    fight(player, enemy, limit=1)

    assert unit.dead
    assert prince.dead
    assert wizard.dead
    assert peep.dead
    assert not unit2.dead, unit2.pretty_print()

    for pos in [5, 6, 7]:
        assert enemy.characters[pos].id == "SBB_CHARACTER_SHEEP"


def test_courtwizard_ranged():
    player = make_player(
        raw=True,
        characters=[
            make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=3, health=6),
        ],
        treasures=[
            '''SBB_TREASURE_HERMES'BOOTS'''
        ]
    )
    enemy = make_player(
        raw=True,
        characters=[make_character(attack=1, health=1)],
    )
    fight(player, enemy, limit=2)

    assert (player.characters[6].attack, player.characters[6].health) == (3, 6)


class _FirstChoice:
    """Random choices that always pick the first (lowest slot) option."""
    def choice(self, seq):
        return min(seq, key=lambda char: char.position)

    def sample(self, seq, k):
        return list(seq)[:k]


def _fight(player, enemy, limit):
    log = []

    def observer(kind, **details):
        if kind == 'attack':
            log.append((details['attacker'], details['defender'],
                        {c.id: (c.attack, c.health) for c in player.valid_characters()}))

    fight(player, enemy, limit=limit, rng=_FirstChoice(), observer=observer)
    return log


def test_court_wizard_attacks_when_attacked_royal_dies():
    player = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=1, tribes=['royal']),
        make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=4, health=2),
    ])
    enemy = make_player(raw=True, characters=[make_character(attack=5, health=50)], treasures=['''SBB_TREASURE_HERMES'BOOTS'''])
    log = _fight(player, enemy, limit=1)

    attackers = [(a.id, d.id) for a, d, _ in log]
    assert attackers == [('', ''), ('SBB_CHARACTER_COURTWIZARD', '')]


def test_court_wizard_ignores_non_royal():
    player = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=1, tribes=['good']),
        make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=4, health=2),
    ])
    enemy = make_player(raw=True, characters=[make_character(attack=5, health=50)], treasures=['''SBB_TREASURE_HERMES'BOOTS'''])
    log = _fight(player, enemy, limit=1)
    assert len(log) == 1


def test_court_wizard_bonus_attack_comes_after_other_death_triggers():
    """The bonus attack waits for everything the death set off: Water Wraith (next to the Royal) has already grown."""
    player = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=1, tribes=['royal']),
        make_character(id='SBB_CHARACTER_WATERWRAITH', position=2, attack=2, health=2),
        make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=4, health=2),
    ])
    enemy = make_player(raw=True, characters=[make_character(attack=5, health=50)], treasures=['''SBB_TREASURE_HERMES'BOOTS'''])
    log = _fight(player, enemy, limit=1)

    wizard_attack = next(entry for entry in log if entry[0].id == 'SBB_CHARACTER_COURTWIZARD')
    assert wizard_attack[2]['SBB_CHARACTER_WATERWRAITH'] == (3, 3)


def test_court_wizard_that_changed_slots_attacks_from_the_slot_it_holds():
    """The bonus attack is the Wizard's: if it was brought back into another slot after the Royal died, whoever now
    holds its old slot does not attack in its place."""
    from sbbbattlesim.combat import attack

    player = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=1, tribes=['royal']),
        make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=4, health=2),
    ])
    enemy = make_player(raw=True, characters=[make_character(attack=5, health=50)])
    attackers = []

    def observer(kind, **details):
        if kind == 'attack':
            attackers.append(details['attacker'])

    player.opponent, enemy.opponent = enemy, player
    player.rng = enemy.rng = _FirstChoice()
    player.observer = enemy.observer = observer
    wizard = player.characters[6]

    # the Wizard has queued its bonus attack (its Royal is dying), then is brought back into slot 7, and a bystander
    # takes slot 6
    player.bonus_attacks.append(wizard)
    player.remove_character(6)
    player.spawn(wizard, 7)
    bystander = player.add_character(make_character(position=6, attack=3, health=3))
    assert player.characters[6] is bystander and player.characters[7] is wizard

    attack(attack_position=1, attacker=enemy, defender=player)

    assert wizard in attackers and bystander not in attackers


@pytest.mark.parametrize('golden', (False, True))
def test_a_bonus_attack_goes_at_the_wizards_enemy_even_when_its_own_side_killed_the_royal(golden):
    """A bonus attack, like any attack, is made at the Wizard's enemy. When Cupid turns one of the Wizard's own
    characters on its own side and that kills a Royal, the attack that killed it came from the Wizard's side: the
    bonus attack still goes at the other player (game.log 2026-12-14, round 14), never at the Wizard's own side."""
    player = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=1, tribes=['royal']),
        make_character(position=5, attack=5, health=50),  # Cupid hits this one, and it turns on the Royal
        make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=4, health=50, golden=golden),
    ])
    enemy = make_player(raw=True, characters=[make_character(id='SBB_CHARACTER_CUPID', attack=1, health=30)],
                        treasures=['''SBB_TREASURE_HERMES'BOOTS'''])
    log = _fight(player, enemy, limit=1)

    wizard_attacks = [(attacker.player, defender.player) for attacker, defender, _ in log
                      if attacker.id == 'SBB_CHARACTER_COURTWIZARD']
    assert wizard_attacks == [(player, enemy)]
    assert player.characters[5] is not None and player.characters[5].health == 50 - 1 - 1  # (Cupid, the Royal: not the Wizard)
    assert enemy.characters[1].health == 30 - 4


@pytest.mark.parametrize('tribes', (['good'], ['evil', 'monster'], ['animal']))
def test_the_world_tree_makes_every_character_a_royal_for_the_court_wizard(tribes):
    """"Your characters count as all types": with The World Tree any character of the Wizard's side that is attacked
    and killed sets off its bonus attack (game.log 2026-12-14, round 14: a Statue, a Wizard's Familiar and Nian did)."""
    player = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=1, tribes=tribes),
        make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=4, health=2),
    ], treasures=['SBB_TREASURE_RADIANTPRISM'])
    enemy = make_player(raw=True, characters=[make_character(attack=5, health=50)],
                        treasures=['''SBB_TREASURE_HERMES'BOOTS'''])
    log = _fight(player, enemy, limit=1)

    assert [attacker.id for attacker, _, _ in log] == ['', 'SBB_CHARACTER_COURTWIZARD']


def test_a_royal_killed_by_the_splash_of_the_attack_counts_as_attacked_and_killed():
    """"Attacked" is every character the attack damages, not only its target: Doombreath's splash killed a Wizard and
    a Royal behind the target, and each brought a bonus attack (Player.log 2026-12-16, round 16)."""
    player = make_player(raw=True, characters=[
        make_character(position=1, attack=1, health=1000),
        make_character(position=5, attack=1, health=1, tribes=['royal']),   # behind slot 1: caught by the splash
        make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=4, health=1000),
    ])
    enemy = make_player(raw=True, characters=[make_character(id='SBB_CHARACTER_DOOMBREATH', attack=10, health=1000)],
                        treasures=['''SBB_TREASURE_HERMES'BOOTS'''])
    log = _fight(player, enemy, limit=1)

    assert player.characters[5] is None
    assert [attacker.id for attacker, _, _ in log] == ['SBB_CHARACTER_DOOMBREATH', 'SBB_CHARACTER_COURTWIZARD']


def test_a_royal_that_comes_back_still_set_off_the_wizard():
    """A Phoenix Feather return puts the same Royal back on the board: that doesn't undo the Wizard's reaction to the
    death (Player.log 2026-12-16, round 16, the dueling Wizards)."""
    player = make_player(raw=True, characters=[
        make_character(position=1, attack=9, health=1, tribes=['royal']),
        make_character(id='SBB_CHARACTER_COURTWIZARD', position=6, attack=4, health=1000),
    ], treasures=['SBB_TREASURE_PHOENIXFEATHER'])
    enemy = make_player(raw=True, characters=[make_character(attack=5, health=1000)],
                        treasures=['''SBB_TREASURE_HERMES'BOOTS'''])
    log = _fight(player, enemy, limit=1)

    assert player.characters[1] is not None        # it came back
    assert [attacker.id for attacker, _, _ in log] == ['', 'SBB_CHARACTER_COURTWIZARD']


def test_a_bonus_attack_is_played_with_the_attack_that_set_it_off_before_the_attacks_queued_beside_it():
    """Each attack has its own bonus queue, and what an attack sets off plays before its queued siblings. My Royal
    dies, queueing my Wizards A and B; A's bonus attack kills their Royal, their Wizard attacks and kills my second
    Royal, which queues A and B again: those two play inside that attack, before the B still waiting from the first."""
    royal = lambda position: make_character(position=position, attack=1, health=1, tribes=['royal'])
    wizard = lambda position: make_character(id='SBB_CHARACTER_COURTWIZARD', position=position, attack=4, health=1000)
    player = make_player(raw=True, characters=[royal(1), royal(5), wizard(6), wizard(7)])
    enemy = make_player(raw=True, characters=[royal(1), royal(5), wizard(6)],
                        treasures=["SBB_TREASURE_HERMES'BOOTS"])
    log = _fight(player, enemy, limit=1)

    order = [('mine' if attacker.player is player else 'theirs', attacker.position) for attacker, _, _ in log]
    assert order == [('theirs', 1), ('mine', 6), ('theirs', 6), ('mine', 6), ('mine', 7), ('mine', 7)]
