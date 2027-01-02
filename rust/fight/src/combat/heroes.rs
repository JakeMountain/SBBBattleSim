//! What each hero does in a fight. Those that change the rules themselves (Beauty, Pup, Celestial Tiger) are in
//! `combat/kit.rs`. The shop side of a hero is in `game/heroes.rs`.
//!
//! To port one: an arm in the function for its moment, its types in `works_on` if it only works on some, and its name in
//! `DONE`. docs/CARD-SCHEMA.md has the whole procedure and the functions you can use.
//!
//! In every function `h.id` is the hero and `side` its player, `1 - side` the other one.

#![allow(clippy::match_single_binding, clippy::single_match, unused_variables)]

use super::characters::one_with;
use super::kit::{Held, Kit};
use super::{Dead, Fight, Unit};
use crate::cards::{card, keyword, tribe, CardId, *};
use crate::referee::Referee;
use crate::rng::Rng;

/// Ported, and passing the parity check against the oracle.
#[rustfmt::skip]
pub const DONE: &[CardId] = &[
    H_KRAMPUS, H_TROPHY_HUNTER, H_SAD_DRACULA, H_EVELLA, H_MUERTE, H_MORDRED, H_MRS_CLAUS,
    H_JACKS_GIANT, H_THE_FATES, H_BIG_BAD_WOLF, H_MIHRI_KING_LION, H_FALLEN_ANGEL, H_CHARON,
    H_GEPPETTO, H_MERLIN,
];

/// Heroes that do nothing in fights. (Zippee's kills are counted for every player: `Spoils::kills`.)
#[rustfmt::skip]
pub const SHOP_ONLY: &[CardId] = &[
    H_HOARD_DRAGON, H_MAD_CATTER, H_THE_CURSED_KING, H_POTION_MASTER, H_PETER_PANTS, H_PIED_PIPER, H_GWEN,
    H_MORGAN_LE_FAY, H_PANS_SHADOW, H_GRANDMOTHER, H_SKIP_THE_TIME_SKIPPER, H_XELHUA, H_SIR_GALAHAD, H_LOKI,
    H_PHOENIX_ANGEL, H_MASK, H_WONDER_WADDLE, H_THE_HEADLESS_HORSEMAN, H_APOCALYPSE, H_KING_MIDAS, H_SHAREBEAR,
    H_THE_SPHINX, H_RUMPLESTILTSKIN, H_ZIPPEE_THE_ZOMBEE, H_IGGY, H_PUFFY, H_GOLDILOCKS, H_MAIDMARIAN3, H_MAIDMARIAN4,
    H_MAIDMARIAN5, H_MAIDMARIAN6,
];

/// The types of characters it works on, so that a test board can put it to work. 0: any.
pub fn works_on(id: CardId) -> u16 {
    match id {
        H_KRAMPUS => tribe::EVIL,
        H_MRS_CLAUS => tribe::GOOD,
        H_MIHRI_KING_LION => tribe::ROYAL,
        H_FALLEN_ANGEL => tribe::EVIL | tribe::GOOD,
        H_EVELLA => tribe::EVIL | tribe::ANIMAL,
        _ => 0,
    }
}

/// A character that a test board gives it to work with, if just any won't do.
pub fn company(id: CardId, rng: &mut Rng) -> Option<CardId> {
    match id {
        H_TROPHY_HUNTER | H_MUERTE => one_with(keyword::LAST_BREATH, rng),
        H_PUP_THE_MAGIC_DRAGON => one_with(keyword::SUPPORT, rng),
        H_MERLIN => Some(C_MONSTER_BOOK),
        H_GEPPETTO => rng.pick(&[C_BLACK_CAT, C_PRINCESS_PEEP, C_BABY_BEAR]),
        _ => None,
    }
}

/// What the hero lends the character `u` in slot `at` (0-3 the front row, 4-6 the back row): (attack, health). The engine
/// takes it away when the character leaves, and gives it to whatever arrives. `kit` knows the side as the fight started
/// (`kit.evil`: how many Evil characters) and what the hero counts (`kit.tally(id)`).
#[inline]
pub(super) fn lends(id: CardId, u: &Unit, at: usize, kit: &Kit) -> (i32, i32) {
    match id {
        H_KRAMPUS if u.is(tribe::EVIL) => (1, 1),
        H_TROPHY_HUNTER if u.last_breaths() => (2, 0),
        H_MRS_CLAUS if u.is(tribe::GOOD) => (1, 1),
        // (its front row)
        H_JACKS_GIANT if at < 4 => (0, 2),
        H_THE_FATES if u.golden => (3, 3),
        H_BIG_BAD_WOLF => (5, 5),
        // (+1/+2 for each Royal it has upgraded this game)
        H_MIHRI_KING_LION if u.is(tribe::ROYAL) => (kit.royals_upgraded, 2 * kit.royals_upgraded),
        // (what the board it started the brawl with earns, for whoever is on it later too)
        H_FALLEN_ANGEL => (if kit.evil >= 3 { 2 } else { 0 }, if kit.good >= 3 { 2 } else { 0 }),
        H_EVELLA if u.is(tribe::EVIL) => (1 + kit.tally(id), 0),
        _ => (0, 0),
    }
}

impl<R: Referee> Fight<'_, R> {
    /// The Slay that the hero gives characters: the attacker killed something. Which characters have it is in
    /// `Kit::gives`. The attacker may be dead: use `slayer_gains`.
    pub(super) fn hero_slay(&mut self, h: Held, side: usize, slot: usize, attacker: &mut Unit) {
        match h.id {
            H_SAD_DRACULA => self.slayer_gains(side, slot, attacker, (2, 0), true),
            H_TROPHY_HUNTER => {
                // (as it is now, with what its other Slays gave it)
                let now = self.unit(side, slot).copied();
                let back = now.map(|_| slot);
                self.last_breaths(&Dead { side, slot, unit: now.unwrap_or(*attacker), back });
            }
            _ => {}
        }
    }

    /// One of its side's characters died: `d.unit`, in `d.slot`. It is off the board. When, among everything else that
    /// reacts to a death, is in `kit::death_step`.
    pub(super) fn hero_friend_died(&mut self, h: Held, d: &mut Dead) {
        let side = d.side;
        match h.id {
            // (level 1 characters don't count as the first to die: they leave it for the next one)
            H_CHARON if card(d.unit.card).tier >= 2 && self.once(side, h.id) => self.dead_gains(d, 2, 1),
            H_EVELLA if d.unit.is(tribe::ANIMAL) => {
                *self.tally(side, h.id) += 1;
                self.refresh(side);
            }
            _ => {}
        }
    }

    /// The last of its side's Last Breaths of one moment has played: that of `d.unit`, in `d.slot`.
    pub(super) fn hero_last_breaths_over(&mut self, h: Held, d: &Dead) {
        match h.id {
            H_MUERTE if self.once(d.side, h.id) => {
                // (one Last Breath: a lent one if it has one, as it plays after its own)
                if d.unit.lent_keywords & keyword::LAST_BREATH != 0 {
                    for t in self.kits[d.side].treasures() {
                        if self.kits[d.side].gives(t.id, &d.unit, d.slot) & keyword::LAST_BREATH != 0 {
                            self.treasure_last_breath(Held { times: 1, ..t }, d);
                        }
                    }
                } else {
                    self.last_breath(d);
                }
            }
            _ => {}
        }
    }

    /// One of its side's characters died and its Last Breath has played. Only asked if there is something in the hand.
    pub(super) fn hero_after_last_breaths(&mut self, h: Held, d: &Dead) {
        match h.id {
            // (its first death uses it up, room or not)
            H_MORDRED if self.once(d.side, h.id) && !self.sides[d.side].hand.is_empty() => {
                // (the leftmost card of the hand)
                let hand = self.sides[d.side].hand.iter().enumerate();
                let leftmost = hand.min_by_key(|(_, u)| u.origin).map_or(0, |(i, _)| i);
                self.summon_from_hand(d.side, d.slot, leftmost);
            }
            _ => {}
        }
    }

    /// Its side summoned characters: they stand in the slots `arrived`.
    pub(super) fn hero_summoned(&mut self, h: Held, side: usize, arrived: &[usize]) {
        match h.id {
            H_GEPPETTO => {
                let level = self.kits[side].level;
                for &at in arrived {
                    self.buff(side, at, level, level);
                }
            }
            _ => {}
        }
    }

    /// Its side casts a spell in the brawl (Deck of Many Things, Monster Book).
    pub(super) fn hero_you_cast(&mut self, h: Held, side: usize, spell: CardId) {
        match h.id {
            // +1/+1 for good to a random one of its characters.
            H_MERLIN => {
                if let Some(to) = self.random(side, |_, _| true) {
                    self.buff_permanent(side, to, 1, 1);
                }
            }
            _ => {}
        }
    }
}
