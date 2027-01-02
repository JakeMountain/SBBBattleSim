# The fight engine

Storybook Brawl fights in Rust, and a Python module (`sbbfight`) to play them from. It is what SBBTracker's odds and its
Fight Replay run on.

| Folder | What it is |
|---|---|
| `fight/` | The engine (crate `sbb-fight`). `src/combat/` has the rules, `src/card_table.rs` the card database, `src/board.rs` the boards it is given |
| `python/` | The Python module (crate and package `sbbfight`). **`python/python/sbbfight/__init__.py` documents everything it offers and the board format** |
| `tools/gen_cards.py` | Writes `card_table.rs` from the tracker's `assets/CardFile.txt`. Never edit that file by hand |

    pip install --no-deps ./rust/python        # needs Rust: https://rustup.rs

In a tracker checkout `tools/build_engine.py` builds it without installing it.

## Where things are

- **When things happen, and in which order: `combat/mod.rs`.** Start with its first comment. `start_of_brawl`, `strike`,
  `settle_deaths`, `slays`, `play_deaths` and `summon_as_is` are the fight.
- **What a card does: a `match` arm in the function for the moment it acts in**, in the file for its kind:
  `characters.rs`, `heroes.rs`, `spells.rs`, `treasures/bonuses.rs` ("Your characters have ...") and `treasures/events.rs`
  ("When ...").
- **Cards that change the rules themselves: `combat/kit.rs`.** What doubles a treasure, what makes a character count as
  another type, how often supports apply, who gives others a Slay or a Last Breath, who attacks first, and the order in
  which cards act at the start of a brawl (`start_step`) and when something dies (`death_step`).
- **Every random choice** is asked of the fight's `Referee` (`referee.rs`). For odds that is a random generator. Fight
  Replay answers with what happened in the log, and hears each event of the fight. A card must never draw by itself.

## Adding a card

1. Find the function for its moment in the file for its kind. Its comment says when it is called and with what. Add an arm
   like those there; a card that acts at two moments gets two.
2. Add it to that file's `DONE`. A card that does nothing in a fight goes in `SHOP_ONLY`. One in neither fights without
   its text, and a test of the tracker (`test_card_coverage.py`) fails.
3. Write a rule test in `tests/` (see the README one folder up).

What holds for every card:

- **How often.** You are told how often a card does its thing, and multiply by it: `u.times()` is 2 for a golden character,
  `h.times` is more than 1 for a treasure that is doubled (Mimic, Celestial Tiger). Only `lends` must not multiply.
- **Stats.** `buff` is for this brawl, `buff_permanent` for good. What is lent for as long as something is true goes in
  `lends`, and the engine takes it back. Never write to a unit's `attack` or `health`.
- **Damage.** `hurt` deals it and plays what the deaths set off. Never set `dead`.
- **Slays.** The slayer may be dead by the time its Slay plays: use `slayer_gains`.
- **Types.** Ask `u.is(tribe::EVIL)`, which knows what its side makes of it. `card(id).tribes` is what is printed.
- **Memory.** Once a brawl: `self.once(side, id)`. A number: `self.tally(side, id)`.
- No `Vec` or `String` while a fight runs: fights must stay fast, and a card that nobody has must cost nothing.
