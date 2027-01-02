//! What each spell does in a fight: the ones you start the brawl with, and those that other cards cast during it. The
//! shop side of a spell is in `game/spells.rs`.
//!
//! To port one: an arm in `cast`, its name in `DONE`. When it plays, among everything that acts at the start of the
//! brawl, is in `kit::start_step`. docs/CARD-SCHEMA.md has the whole procedure and the functions you can use.

#![allow(clippy::match_single_binding, clippy::single_match, unused_variables)]

use super::{old_rule, Dead, Fight, Unit, BEHIND};
use crate::cards::{card, keyword, CardId, *};
use crate::referee::{Event, Referee, Word};
use crate::rng::Rng;

/// Ported, and passing the parity check against the oracle.
#[rustfmt::skip]
pub const DONE: &[CardId] = &[
    S_FALLING_STARS, S_EARTHQUAKE, S_KIDNAP, S_FIREBALL, S_HERMES_MAGIC_BEANS, S_POISON_APPLE, S_PIGOMORPH,
    S_RIDE_OF_THE_VALKYRIES, S_BLESSING_OF_ATHENA, S_LIGHTNING_BOLT, S_SMITE, S_SHRIVEL, S_FOG,
    S_TOIL_AND_TROUBLE,
];

/// Spells whose whole effect is in the shop, "if you win" and "this brawl" included.
#[rustfmt::skip]
pub const SHOP_ONLY: &[CardId] = &[
    S_SHARD_OF_THE_ICE_QUEEN, S_FORBIDDEN_FRUIT, S_SHRINK_DRINK, S_FREE_ROLL, S_MAGIC_RESEARCH, S_ROLL_THE_DICE,
    S_SUGAR_AND_SPICE, S_WITCHS_BREW, S_FOR_GLORY, S_GENIES_WISH, S_RECKLESS_WAGER, S_TRUE_LOVES_KISS, S_LUNAS_GRACE,
    S_TURKISH_DELIGHT, S_WISH_UPON_A_STAR, S_GINGERBREAD_PARTY, S_EXPO_NATURAL_GROWTH, S_JEKYLLS_CONCOCTION,
    S_BEAUTYS_INFLUENCE, S_HEALING_POTION, S_POTION_OF_HEROISM, S_CANDY_CANNON, S_MIXAWIZZLE, S_SPINNING_GOLD,
    S_MASQUERADE_BALL, S_BURNING_PALM, S_STONESKIN, S_FEED_THE_KRAKEN, S_WIZARDS_TEST, S_QUEENS_GRACE, S_HI_HO,
    S_THE_END, S_BLAZE_OF_GLORY, S_LUCKY_COIN, S_CROC_BAIT, S_GIGANTIFY, S_FIERCEIFY, S_KNIGHTHOOD, S_EVILTWIN,
    S_EVILTWIN2, S_DRINK_ME_POTION, S_IT_WAS_ALL_A_DREAM,
];

/// A character that a test board gives it to work with, if just any won't do.
pub fn company(id: CardId, rng: &mut Rng) -> Option<CardId> {
    match id {
        _ => None,
    }
}

/// What a card casts that casts "a random spell" in a fight.
#[rustfmt::skip]
const RANDOM: &[CardId] = &[
    S_FALLING_STARS, S_EARTHQUAKE, S_RIDE_OF_THE_VALKYRIES, S_BLESSING_OF_ATHENA, S_LIGHTNING_BOLT, S_FIREBALL, S_SHRIVEL,
    S_POISON_APPLE, S_SMITE, S_PIGOMORPH,
];
/// At the start of the brawl (Deck of Many Things) it can be one of these too.
const RANDOM_AT_THE_START: &[CardId] = &[S_TOIL_AND_TROUBLE, S_FOG];

/// A random spell for a side of this level, or none if there is no such spell. As the oracle: level 3 counts as low
/// enough at any level.
pub(super) fn random_spell(level: u8, at_the_start: bool, referee: &mut impl Referee) -> Option<CardId> {
    let low = |&id: &CardId| card(id).tier <= level.max(3);
    let more = if at_the_start { RANDOM_AT_THE_START } else { &[] };
    let spells: arrayvec::ArrayVec<CardId, 16> = RANDOM.iter().chain(more).copied().filter(low).collect();
    (!spells.is_empty()).then(|| referee.card(&spells))
}

impl<R: Referee> Fight<'_, R> {
    /// The spell does what it does. (To cast one from another card: `cast_spell`, which tells whoever reacts to spells.)
    pub(super) fn cast(&mut self, side: usize, spell: CardId) {
        self.acts(side, None, spell, Word::Spell);
        self.saw(Event::Cast { side, spell });
        self.spell_acts(side, spell);
        self.done();
    }

    fn spell_acts(&mut self, side: usize, spell: CardId) {
        let foe = 1 - side;
        match spell {
            S_FALLING_STARS => {
                for s in 0..2 {
                    for to in self.slots(s, |_, _| true) {
                        self.damage(s, to, 1);
                    }
                }
                self.settle_deaths(None);
            }
            S_EARTHQUAKE => {
                let targets = self.slots(foe, |slot, _| slot < 4);
                self.hurt(foe, &targets, 2);
            }
            S_FIREBALL => {
                let target = self.random(foe, |slot, _| slot < 4).or_else(|| self.random(foe, |slot, _| slot >= 4));
                if let Some(target) = target {
                    self.hurt(foe, &self.slots(foe, |slot, _| slot == target || BEHIND[target].contains(&slot)), 3);
                }
            }
            S_LIGHTNING_BOLT => {
                if let Some(target) = self.random(foe, |slot, _| slot >= 4) {
                    self.hurt(foe, &[target], 10);
                }
            }
            S_SMITE => {
                if let Some(target) = self.random(foe, |_, _| true) {
                    self.hurt(foe, &[target], 30);
                }
            }
            // -12/-12 this brawl, maximum Health included. Nothing that answers damage sees it.
            S_SHRIVEL => {
                if let Some(target) = self.random(foe, |_, _| true) {
                    if self.sides[side].old_rules & old_rule::SHRIVEL_IS_DAMAGE != 0 {
                        self.buff(foe, target, -12, 0);
                        self.lose_health(foe, target, 12);
                    } else {
                        self.buff(foe, target, -12, -12);
                        self.settle_deaths(None);
                    }
                }
            }
            // A Ranged enemy with more than 1 Attack has 1 Attack this brawl.
            S_FOG => {
                let strong = |_, u: &Unit| u.has(keyword::RANGED) && u.shown_attack() > 1;
                if let Some(target) = self.random(foe, strong) {
                    let spare = self.sides[foe].units[target].map_or(0, |u| u.shown_attack() - 1);
                    self.buff(foe, target, -spare, 0);
                }
            }
            S_TOIL_AND_TROUBLE => {
                let mut mine = self.slots(side, |_, _| true);
                self.referee.two_characters(&self.sides, side, &mut mine);
                for &to in mine.iter().take(2) {
                    self.buff_permanent(side, to, 2, 2);
                }
            }
            S_POISON_APPLE => {
                if let Some(target) = self.random(foe, |_, _| true) {
                    self.health_to_one(foe, target, true);
                }
            }
            S_PIGOMORPH => {
                if let Some(target) = self.random(foe, |_, u| u.card != C_PIG) {
                    self.transform(foe, target, Unit::token(C_PIG, 10));
                }
            }
            // These two act in the shop when you buy them. Here another card casts them during the brawl.
            S_RIDE_OF_THE_VALKYRIES => {
                for to in self.slots(side, |_, _| true) {
                    self.buff(side, to, 4, 0);
                }
            }
            S_BLESSING_OF_ATHENA => {
                for to in self.slots(side, |_, _| true) {
                    self.buff_permanent(side, to, 1, 1);
                }
            }
            _ => {}
        }
    }

    /// One of the other side's characters died, `d.unit`: what the spells that `side` cast this round do then.
    pub(super) fn spells_foe_died(&mut self, side: usize, d: &Dead) {
        // Kidnap: the first of level 2 or more, with what it keeps after the brawl. Two casts give two copies.
        let kidnaps = self.sides[side].spells.iter().filter(|&&s| s == S_KIDNAP).count();
        if kidnaps > 0 && card(d.unit.card).tier >= 2 && self.once(side, S_KIDNAP) {
            for _ in 0..kidnaps {
                self.spoils[side].cards.push(d.unit.as_kept());
            }
        }
    }
}
