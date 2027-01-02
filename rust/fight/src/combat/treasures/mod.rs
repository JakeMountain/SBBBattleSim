//! What each treasure does in a fight: `bonuses.rs` has those that only say "your characters have ...", `events.rs`
//! those that do something at a moment. The ones that change the rules themselves (Mimic, Evil Eye, ...) are in
//! `combat/kit.rs`. The shop side of a treasure is in `game/treasures.rs`.

pub mod bonuses;
pub mod events;

use super::characters::one_with;
use crate::cards::{keyword, CardId, *};
use crate::rng::Rng;

/// Treasures that do nothing in fights. (Forking Rod and Wand of Weirding cast spells twice in the shop, so a side comes
/// to the fight with both casts.)
#[rustfmt::skip]
pub const SHOP_ONLY: &[CardId] = &[
    T_MAGIC_RUNES, T_LOCKED_CHEST, T_RING_OF_REGENERATION, T_SPINNING_WHEEL, T_FAIRY_TAIL, T_PIGGIE_BANK,
    T_SECRET_STASH, T_DARK_CONTRACT, T_BOILING_BEAKER, T_BIG_BOOK_OF_SPELLS, T_SKIPS_SKIPPING_STONE, T_FANCY_PANTS,
    T_TREASURE_MAP, T_MERLINS_HAT, T_CRYSTAL_BALL, T_SKY_CASTLE, T_FOOLS_GOLD, T_FORKING_ROD, T_KRAMPUS_SLEIGH,
    T_HAND_OF_MIDAS, T_STAFF_OF_THE_OLD_TOAD, T_EMBIGGENING_STONE, T_WAND_OF_WEIRDING, T_PANDORAS_BOX, T_BLACK_PRISM,
    T_EXCALIBUR, T_THE_HOLY_GRAIL,
];

/// A character that a test board gives a treasure to work with, if just any won't do.
pub fn company(id: CardId, rng: &mut Rng) -> Option<CardId> {
    match id {
        T_EVIL_EYE | T_HORN_OF_OLYMPUS => one_with(keyword::SUPPORT, rng),
        T_BAD_MOON | T_CLOAK_OF_THE_ASSASSIN => one_with(keyword::SLAY, rng),
        T_REDUPLICATOR | T_SUMMONING_PORTAL => rng.pick(&[C_BLACK_CAT, C_PRINCESS_PEEP, C_BABY_BEAR, C_TWEEDLE_DEE]),
        T_TELL_TALE_QUIVER => one_with(keyword::RANGED, rng),
        T_NOBLE_STEED => one_with(keyword::QUEST, rng),
        _ => None,
    }
}

/// The types of characters a treasure works on, so that a test board can put it to work. 0: any.
pub fn works_on(id: CardId) -> u16 {
    match bonuses::works_on(id) {
        0 => events::works_on(id),
        types => types,
    }
}
