//! Treasures that give your characters stats for as long as you have them ("Your Dragons have +5/+5").
//!
//! To port one: an arm in `lends`, its types in `works_on` if it only works on some, and its name in `DONE`.
//! docs/CARD-SCHEMA.md has the whole procedure.

#![allow(clippy::match_single_binding)]

use crate::cards::{card, keyword, tribe, CardId, *};
use crate::combat::kit::Kit;
use crate::combat::{quest_length, Unit, SLOTS};

/// Ported, and passing the parity check against the oracle.
#[rustfmt::skip]
pub const DONE: &[CardId] = &[
    // For everyone, or for a type or an ability.
    T_POWER_ORB, T_EYE_OF_ARES, T_NEEDLE_NOSE_DAGGERS, T_MOONSONG_HORN, T_THREE_OF_SHIELDS, T_THREE_OF_SWORDS,
    T_FAIRY_QUEENS_WAND, T_MONKEYS_PAW, T_DANCING_SWORD, T_FOUNTAIN_OF_YOUTH, T_DRAGON_NEST, T_DEEPSTONE_MINE,
    T_CORRUPTED_HEARTWOOD, T_CROWN_OF_ATLAS, T_SHEPHERDS_SLING, T_NOBLE_STEED, T_CLOAK_OF_THE_ASSASSIN,
    T_EASTER_EGG,
    // For a place on the board.
    T_STING, T_MAGIC_SWORD_100, T_HAUNTED_HELM, T_THE_SINGING_SWORD, T_SWORD_OF_FIRE_AND_ICE, T_TELL_TALE_QUIVER,
];

/// What the treasure lends the character `u` in slot `at` (0-3 the front row, 4-6 the back row), once: (attack, health).
/// The engine doubles it with a Mimic, takes it away when the character leaves, and gives it to whatever arrives.
///
/// `u.is(tribe::GOOD)`, `u.golden`, `u.slays()` and `u.has(keyword::RANGED)` ask about the character, `card(u.card)`
/// about its card, `kit` about its side as the fight started (`kit.size`: how many characters).
#[inline]
pub(in crate::combat) fn lends(id: CardId, u: &Unit, at: usize, kit: &Kit) -> (i32, i32) {
    let both = |on: bool, n: i32| if on { (n, n) } else { (0, 0) };
    let front = at < 4;
    let first = at == 0;
    // (a card in the hand is in neither row)
    let back = (4..SLOTS).contains(&at);
    match id {
        T_POWER_ORB | T_MOONSONG_HORN => (1, 1),
        T_EYE_OF_ARES => (5, 0),
        // (until its player loses a brawl: `game/treasures.rs` takes it away then)
        T_NEEDLE_NOSE_DAGGERS => (2, 0),
        T_THREE_OF_SHIELDS => (0, 3),
        T_THREE_OF_SWORDS => (3, 0),
        T_FAIRY_QUEENS_WAND => (7, 7),
        T_MONKEYS_PAW => both(kit.size < 7, 5),
        T_DANCING_SWORD => both(u.is(tribe::EVIL), 1),
        T_FOUNTAIN_OF_YOUTH => both(u.is(tribe::GOOD), 1),
        T_DRAGON_NEST => both(u.is(tribe::DRAGON), 5),
        T_DEEPSTONE_MINE => both(u.is(tribe::DWARF), 2),
        // (what these two make of a type is in `combat/kit.rs`)
        T_CORRUPTED_HEARTWOOD => (u.is(tribe::ANIMAL | tribe::TREANT) as i32, 0),
        T_CROWN_OF_ATLAS => both(u.is(tribe::ANIMAL), 1),
        T_SHEPHERDS_SLING => both(card(u.card).tier <= 3, 1),
        // (a quest character stays one after its quest is done)
        T_NOBLE_STEED => both(quest_length(u.card) > 0, 1),
        T_CLOAK_OF_THE_ASSASSIN => both(u.slays(), 3),
        // (what it gives after a win: `for_a_win`)
        T_EASTER_EGG => both(u.golden, 3),
        T_STING => (10 * first as i32, 0),
        T_MAGIC_SWORD_100 => (100 * first as i32, 0),
        T_HAUNTED_HELM => (0, 10 * first as i32),
        T_THE_SINGING_SWORD => (15 * front as i32, 0),
        T_SWORD_OF_FIRE_AND_ICE => (6 * back as i32, 6 * front as i32),
        T_TELL_TALE_QUIVER => both(back && u.has(keyword::RANGED), 3),
        _ => (0, 0),
    }
}

/// What a won brawl gives each of its survivors for good, Attack and Health alike.
pub(in crate::combat) fn for_a_win(kit: &Kit) -> i32 {
    kit.held.iter().filter(|h| h.id == T_EASTER_EGG).map(|h| h.times).sum()
}

/// What it lends each character of the other side.
pub(in crate::combat) fn lends_foe(id: CardId) -> (i32, i32) {
    match id {
        T_EYE_OF_ARES => (5, 0),
        _ => (0, 0),
    }
}

/// The types of characters it works on. 0: any.
pub(super) fn works_on(id: CardId) -> u16 {
    match id {
        T_CORRUPTED_HEARTWOOD => tribe::ANIMAL | tribe::TREANT,
        T_CROWN_OF_ATLAS => tribe::ANIMAL,
        T_DANCING_SWORD => tribe::EVIL,
        T_FOUNTAIN_OF_YOUTH => tribe::GOOD,
        T_DRAGON_NEST => tribe::DRAGON,
        T_DEEPSTONE_MINE => tribe::DWARF,
        _ => 0,
    }
}
