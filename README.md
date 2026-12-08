# SBBBattleSim

Battle simulator for Storybook Brawl, used by [SBBTracker](https://github.com/JakeMountain/SBBTracker) to
show win odds before each fight.

This is a fork of [SBBTracker/SBBBattleSim](https://github.com/SBBTracker/SBBBattleSim), which was archived
in 2022. It is maintained for the revived game, whose card pool and rules have changed since then. All
credit for the original simulator goes to its authors.

## Using it

SBBTracker includes this repo as a git submodule at `sbbtracker/SBBBattleSim` and installs it with
`pip install ./sbbtracker/SBBBattleSim`. The entry points are `sbbbattlesim.from_state` (turns the tracker's
board state into simulator input) and `sbbbattlesim.simulate`.

## Contributing

Report simulator bugs (wrong odds, unsupported cards) on the
[SBBTracker issue tracker](https://github.com/JakeMountain/SBBTracker/issues), ideally with the game's
`Player.log` (remove the `Session Ticket:` line first).

## License

GPL-3.0, as in the original. See [LICENSE](LICENSE).
