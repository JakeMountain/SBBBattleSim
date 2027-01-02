# SBBBattleSim

Battle simulator for Storybook Brawl, used by [SBBTracker](https://github.com/JakeMountain/SBBTracker) to
show win odds before each fight.

This is a fork of [SBBTracker/SBBBattleSim](https://github.com/SBBTracker/SBBBattleSim), which was archived
in 2022. It is maintained for the revived game, whose card pool and rules have changed since then. All
credit for the original simulator goes to its authors.

## Using it

SBBTracker includes this repo as a git submodule at `sbbtracker/SBBBattleSim` and installs it with
`pip install --no-deps ./sbbtracker/SBBBattleSim/rust/python`, which builds the engine (it needs
[Rust](https://rustup.rs)). The module is `sbbfight`:

```python
import sbbfight
odds = sbbfight.simulate(data, 10_000, threads=4)   # how often each result came up
```

**The simulator is the Rust engine in [rust/](rust/README.md).** The Python package `sbbbattlesim` is what it was ported
from, and about a thousand times slower. Nothing plays fights with it any more. It stays because the rule tests in `tests/`
set up their boards with its classes; the fights themselves go to the Rust engine (`tests/rust_engine.py`). Fix and add
cards in `rust/` only.

`data` is plain dicts, one per player:

```python
{"player id": {"hero": "SBB_HERO_...", "level": 5,                    # level: added to the damage a win deals
               "characters": [{"id": "SBB_CHARACTER_...", "attack": 4, "health": 4, "golden": False,
                               "cost": 4, "position": 1,              # 1-4 front row, 5-7 back row
                               "tribes": ["evil", "monster"], "quest_counter": 0}],
               "treasures": ["SBB_TREASURE_..."], "spells": ["SBB_SPELL_..."],  # spells: cast this turn
               "hand": [<characters, as above>],
               "mihri_buff": 0,                                       # Mihri, King Lion only
               "knocked_out": False,                                  # optional: a knocked-out player's ghost
               "everywhere": {"monster": [6, 0]}}}                    # optional: see below
```

`knocked_out: True` says the player is already out of the game and this board is its ghost: it fights with its
board and treasures but without its hero's ability (Celestial Tiger's doubling, Mihri's aura, Sad Dracula's
"attack first"). The tracker sets it when the hero's health is 0 or less at the start of the fight.

`everywhere` is what the player's "everywhere" effects (The Chupacabra's Slay for Monsters, Puff Puff's Last Breath
for Puff Puffs) give each new card of a tribe they get: a Mirror Mirror copy, a token, a random summon. The game keeps
it on the player and the log never shows it, so it is none unless given (the tracker learns it from fights).

Ids are always `SBB_` card ids. Stats are the ones shown when the fight starts, so everything done in the shop is
already in them. The tracker builds this in `sbbtracker/sim_input.py`.

What each card does is in `rust/fight/src/combat/` ([where, and how to add one](rust/README.md)). A card the engine doesn't
play fights as plain stats (a character) or does nothing (a treasure, spell or hero), without any warning;
`sbbfight.CARDS[id].played` says which.

### Randomness and watching a fight

`sbbfight.watch(data, watcher, seed=0)` plays one fight for a `sbbfight.Watcher`: `saw(kind, *what)` hears everything that
happens (attacks, damage, deaths, summons, spells, which card acts), and `choose(...)` is asked for every random choice and
may make it. SBBTracker's fight replay (`tools/fight_replay.py`) uses both to replay real fights from the game's log and
find where the simulator first does something else. What is asked and reported is described in
`rust/python/python/sbbfight/__init__.py`.

## Tests

```sh
pip install pytest && pip install --no-deps ./rust/python
python -m pytest tests -q -p no:cacheprovider                                   # the rules of the game
python -m pytest rust/python/tests -q -p no:cacheprovider --rootdir rust/python   # the module itself
```

The rule tests build players with `tests.make_player`, play `fight(...)` and look at the players afterwards. The fight is
played by the Rust engine. A test that is about the Python classes (events, registries), or that the engine can't be asked,
is skipped, with its reason in `tests/rust_engine.json`; don't add to that list to get a rule test to pass.
`SBB_ENGINE=python` runs them on the old engine.

## Contributing

Report simulator bugs (wrong odds, unsupported cards) on the
[SBBTracker issue tracker](https://github.com/JakeMountain/SBBTracker/issues), ideally with the game's
`Player.log` (remove the `Session Ticket:` line first).

## License

GPL-3.0, as in the original. See [LICENSE](LICENSE).
