# SBBBattleSim

Battle simulator for Storybook Brawl, used by [SBBTracker](https://github.com/JakeMountain/SBBTracker) to
show win odds before each fight.

This is a fork of [SBBTracker/SBBBattleSim](https://github.com/SBBTracker/SBBBattleSim), which was archived
in 2022. It is maintained for the revived game, whose card pool and rules have changed since then. All
credit for the original simulator goes to its authors.

## Using it

SBBTracker includes this repo as a git submodule at `sbbtracker/SBBBattleSim` and installs it with
`pip install --no-deps ./sbbtracker/SBBBattleSim`. The entry point is `sbbbattlesim.simulate.simulate_brawl(data, k)`:
it runs `k` fights and returns their results. The tracker calls it on its own long-lived process pool. `simulate`
does the same but starts a new pool on every call.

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
already in them. The tracker builds this in `sbbtracker/sim_input.py`. `sbbbattlesim.from_state`, which builds it
from the tracker's parsed log lines, is kept for this repo's tests.

Each card's behavior is a class in `sbbbattlesim/{characters,treasures,spells,heroes}/<card id>.py`, found by
card id. A card id with no class fights as plain stats (a character) or does nothing (a treasure, spell or hero),
without any warning.

### Randomness and watching a fight

One fight is `sbbbattlesim.combat.fight(p1, p2, rng=None, observer=None)`, with two `Player(id=..., **data)`.

- **`rng`** makes every random choice in the fight: who attacks first on a tie, attack targets, spell targets,
  random summons and spells. Anything with `random.Random`'s `choice` and `sample` will do, e.g.
  `random.Random(seed)`. By default it's the `random` module's shared generator, so `random.seed()` steers fights.
  Card code reaches it as `player.rng` (`self.player.rng`, `self.manager.player.rng`, ...) and must never call the
  `random` module itself: `tests/test_rng.py` checks that.
- **`observer`**, if given, is called as `observer(kind, **details)` while the fight runs: `attack` (attacker,
  defender), `damage` (source, target, amount), `death` (character), `summon` (character), `transform` (old, new),
  `spell` (player, spell, target). It must only watch. SBBTracker's fight replay (`tools/fight_replay.py`) uses both
  to replay real fights from the game's log and find where the simulator first does something else.

## Tests

```sh
python -m pytest tests -q -p no:cacheprovider
```

## Contributing

Report simulator bugs (wrong odds, unsupported cards) on the
[SBBTracker issue tracker](https://github.com/JakeMountain/SBBTracker/issues), ideally with the game's
`Player.log` (remove the `Session Ticket:` line first).

## License

GPL-3.0, as in the original. See [LICENSE](LICENSE).
