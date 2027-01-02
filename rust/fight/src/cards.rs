//! The card database: static facts only (printed stats, tribes, keywords). What a card *does* lives in
//! `combat/` (in a fight) and `game/` (in the shop); which cards are done is in `coverage.rs`.

pub use crate::card_table::*;

/// Index into `CARDS`. Use the generated constants (`C_BLACK_CAT`), never a bare number.
pub type CardId = u16;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Character,
    Spell,
    Treasure,
    Hero,
}

#[derive(Debug)]
pub struct Card {
    /// The game's own id, as the oracle and the logs use it ("SBB_CHARACTER_BLACKCAT").
    pub id: &'static str,
    pub name: &'static str,
    pub kind: Kind,
    /// The level a hero needs to see it (the community says "level 3 character").
    pub tier: u8,
    pub cost: u8,
    pub attack: i32,
    pub health: i32,
    pub golden_attack: i32,
    pub golden_health: i32,
    /// Bits of `tribe`.
    pub tribes: u16,
    /// Bits of `keyword`.
    pub keywords: u8,
    /// Can the shop offer it?
    pub in_pool: bool,
    pub has_text: bool,
}

/// Tribe bits, in the order of TRIBES in tools/gen_cards.py.
pub mod tribe {
    pub const ANIMAL: u16 = 1;
    pub const DRAGON: u16 = 1 << 1;
    pub const DWARF: u16 = 1 << 2;
    pub const EGG: u16 = 1 << 3;
    pub const FAIRY: u16 = 1 << 4;
    pub const MAGE: u16 = 1 << 5;
    pub const MONSTER: u16 = 1 << 6;
    pub const ROYAL: u16 = 1 << 7;
    pub const PUFF: u16 = 1 << 8;
    pub const TREANT: u16 = 1 << 9;
    pub const GOOD: u16 = 1 << 10;
    pub const EVIL: u16 = 1 << 11;
    pub const COUNT: usize = 12;
    /// Lower-case names, as the oracle writes them, by bit.
    pub const NAMES: [&str; COUNT] =
        ["animal", "dragon", "dwarf", "egg", "fairy", "mage", "monster", "royal", "puff", "treant", "good", "evil"];
}

/// Keyword bits, in the order of KEYWORDS in tools/gen_cards.py.
pub mod keyword {
    pub const FLYING: u8 = 1;
    pub const RANGED: u8 = 1 << 1;
    pub const SLAY: u8 = 1 << 2;
    pub const LAST_BREATH: u8 = 1 << 3;
    pub const SUPPORT: u8 = 1 << 4;
    pub const QUEST: u8 = 1 << 5;
}

#[inline]
pub fn card(id: CardId) -> &'static Card {
    &CARDS[id as usize]
}

/// The card with the game's id `id` ("SBB_CHARACTER_BLACKCAT").
pub fn by_id(id: &str) -> Option<CardId> {
    CARDS.iter().position(|c| c.id == id).map(|i| i as CardId)
}

impl Card {
    pub fn stats(&self, golden: bool) -> (i32, i32) {
        if golden {
            (self.golden_attack, self.golden_health)
        } else {
            (self.attack, self.health)
        }
    }

    pub fn is_quest(&self) -> bool {
        self.keywords & keyword::QUEST != 0
    }
}
