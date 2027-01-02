//! A character: on a board, in the hand, in the shop or in a fight.

use super::characters;
use crate::cards::{card, keyword, tribe, CardId, Kind};

/// `Unit::origin` of a character that didn't start the fight on the board.
pub const SUMMONED: u8 = 255;
/// `Unit::origin` of the card at index i of `Side::inside`, out of the Captain Croc that held it: this plus i. What it
/// gains for good goes back to that card.
pub(super) const FROM_INSIDE: u8 = 100;

/// Bits of `Unit::marks`: what a card did to this very character for the rest of the brawl.
pub(super) mod mark {
    /// Not a character: a dead attacker that still holds its slot while its slays play.
    pub const HOLDS_SLOT: u8 = 1;
    /// Mirror Mirror summons a copy of it when it dies.
    #[allow(dead_code)] // (for T-06b)
    pub const MIRRORED: u8 = 1 << 1;
    /// The attack that is playing hit it. (Only kept for a side with a Court Wizard.)
    pub const ATTACKED: u8 = 1 << 2;
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Unit {
    pub card: CardId,
    pub golden: bool,
    /// What it costs in the shop: breaks ties for "strongest" and "weakest".
    pub cost: u8,
    /// Its own types. What it counts as (Beauty, Crown of Atlas, ...) is what `is` answers.
    pub tribes: u16,
    pub(super) counts_as: u16,
    /// Own stats, without what the board lends. What it has for this brawl only is in them: see `brawl`.
    pub attack: i32,
    pub health: i32,
    pub damage: i32,
    pub aura_attack: i32,
    pub aura_health: i32,
    /// The part of its own stats that ends with the brawl, and what of that stays if its player wins.
    pub brawl: (i16, i16),
    pub if_won: (i16, i16),
    /// Lent Health that a Poison Apple took in: its end takes nothing away.
    pub(super) absorbed: i32,
    /// What is left of its quest; 0 when it has none or is done.
    pub quest: u16,
    /// The slot it started the fight in, or SUMMONED (or FROM_INSIDE and up). Permanent gains go back to that character.
    pub origin: u8,
    /// Another character that this one holds, 0 for none: 1 + its index in `Side::inside` (and `Player::inside`).
    /// Captain Croc: the one it swallowed. Any other card: what it turns back into after the brawl.
    pub holds: u8,
    /// A golden Captain Croc holds this many more, which follow that one in the list.
    pub holds_more: u8,
    /// A copy of a Captain Croc (Southern Siren's, ...): it shares the cards it holds with the first one, without what
    /// they have for this brawl only, and what comes out of it is another one like them.
    pub(super) shares: bool,
    /// Its player got it in this shop phase, or in the brawl before it (Candy Cannon).
    pub new_this_round: bool,
    pub(super) dead: bool,
    pub(super) has_attacked: bool,
    /// Riverwish Mermaid's lent slays: regular and golden copies.
    pub(super) river: [u8; 2],
    /// Extra times each of its slays triggers (Baba Yaga).
    pub(super) extra_slays: u8,
    /// Keywords that a treasure, a hero or a support gives it now.
    pub(super) lent_keywords: u8,
    pub(super) marks: u8,
    /// Its number, 0 for none, if it has or had an attack out of turn to make: it is found by that where it stands then.
    pub(super) ticket: u8,
    /// The Attack and Health that Bearstine's doubling has given it this brawl: not doubled again.
    pub(super) doubled: (i32, i32),
}

impl Unit {
    /// A fresh copy of a card with its printed stats.
    pub fn new(id: CardId, golden: bool) -> Unit {
        let c = card(id);
        debug_assert!(c.kind == Kind::Character, "{} is no character", c.name);
        let (attack, health) = c.stats(golden);
        let quest = characters::quest_length(id);
        Unit {
            card: id,
            golden,
            cost: c.cost,
            tribes: c.tribes,
            counts_as: c.tribes,
            attack,
            health,
            quest,
            origin: SUMMONED,
            ..Unit::default()
        }
    }

    pub(super) fn token(id: CardId, stat: i32) -> Unit {
        Unit { attack: stat, health: stat, ..Unit::new(id, false) }
    }

    /// Did it start the fight on the board?
    #[inline]
    pub(super) fn started(&self) -> bool {
        self.origin < FROM_INSIDE
    }

    /// Is it off the board but for its death, which is still to play?
    #[inline]
    pub fn is_dead(&self) -> bool {
        self.dead
    }

    /// The types it counts as now (bits of `tribe`), what its side makes of it included.
    #[inline]
    pub fn types_here(&self) -> u16 {
        self.counts_as
    }

    pub fn is_ranged(&self) -> bool {
        self.has(keyword::RANGED)
    }

    /// The Attack it shows and hits for.
    #[inline]
    pub fn shown_attack(&self) -> i32 {
        (self.attack + self.aura_attack).max(0)
    }

    /// The Health it has when undamaged.
    #[inline]
    pub fn max_health(&self) -> i32 {
        self.health + self.aura_health
    }

    #[inline]
    pub fn current_health(&self) -> i32 {
        self.max_health() - self.damage
    }

    /// Does it count as this type (or one of these)? What a hero or treasure makes of it included.
    #[inline]
    pub fn is(&self, tribe: u16) -> bool {
        self.counts_as & tribe != 0
    }

    /// Changes what it is by itself, for good (Evil Twin, Beauty's Influence).
    pub fn set_tribes(&mut self, tribes: u16) {
        self.tribes = tribes;
        self.counts_as = tribes;
    }

    /// `set_tribes` for a turn from Good to Evil or back.
    pub fn turn(&mut self, to: u16) {
        self.set_tribes(self.tribes & !(tribe::GOOD | tribe::EVIL) | to);
    }

    /// Its own types as its player's hero and treasures make them (`kit::types_with`).
    pub fn count_as(&mut self, types: u16) {
        self.counts_as = types;
    }

    /// Does its card have this keyword? For Slay and Last Breath, `slays` and `last_breaths` count lent ones too.
    #[inline]
    pub fn has(&self, keyword: u8) -> bool {
        card(self.card).keywords & keyword != 0
    }

    /// Has it a Slay ability: its own, Riverwish Mermaid's, or one from a hero or treasure?
    #[inline]
    pub fn slays(&self) -> bool {
        self.lent_keywords & keyword::SLAY != 0 || characters::own_slays(self.card)
    }

    /// Has it a Last Breath: its own, or one from a treasure?
    #[inline]
    pub fn last_breaths(&self) -> bool {
        self.lent_keywords & keyword::LAST_BREATH != 0 || self.has(keyword::LAST_BREATH)
    }

    /// Dead, and its death hasn't played yet?
    #[inline]
    pub(super) fn is_due(&self) -> bool {
        self.dead && self.marks & mark::HOLDS_SLOT == 0
    }

    /// 1, or 2 for a golden character: what most abilities multiply by.
    #[inline]
    pub fn times(&self) -> i32 {
        1 + self.golden as i32
    }

    /// What a bonus of (attack, health) comes to on this character.
    #[inline]
    pub(super) fn received(&self, attack: i32, health: i32) -> (i32, i32) {
        characters::received(self, attack, health)
    }

    /// Adds to its own stats for good.
    #[inline]
    pub fn gain(&mut self, attack: i32, health: i32) {
        let (attack, health) = self.received(attack, health);
        self.attack += attack;
        self.health += health;
    }

    /// Adds to its own stats until the brawl is over ("this brawl").
    #[inline]
    pub fn gain_this_brawl(&mut self, attack: i32, health: i32) {
        let (attack, health) = self.received(attack, health);
        self.attack += attack;
        self.health += health;
        self.brawl.0 = self.brawl.0.saturating_add(attack as i16);
        self.brawl.1 = self.brawl.1.saturating_add(health as i16);
    }

    /// "... this brawl. If you win, this bonus is permanent."
    pub fn gain_if_won(&mut self, attack: i32, health: i32) {
        self.gain_this_brawl(attack, health);
        let (attack, health) = self.received(attack, health);
        self.if_won.0 += attack as i16;
        self.if_won.1 += health as i16;
    }

    /// Takes over what another has for this brawl only, when the two are combined.
    pub fn add_brawl_bonus(&mut self, from: &Unit) {
        self.brawl = (self.brawl.0 + from.brawl.0, self.brawl.1 + from.brawl.1);
        self.if_won = (self.if_won.0 + from.if_won.0, self.if_won.1 + from.if_won.1);
    }

    /// The brawl is over: what was for this brawl goes.
    pub fn brawl_over(&mut self, won: bool) {
        let (attack, health) = std::mem::take(&mut self.brawl);
        self.attack -= attack as i32;
        self.health -= health as i32;
        self.doubled = (0, 0);
        let (attack, health) = std::mem::take(&mut self.if_won);
        if won {
            self.attack += attack as i32;
            self.health += health as i32;
        }
    }

    /// Upgrades it: the golden card's stats and abilities, its bonuses kept. Nothing if it is golden already.
    pub fn upgrade(&mut self) {
        if !self.golden {
            let (plain, golden) = (card(self.card).stats(false), card(self.card).stats(true));
            self.golden = true;
            self.attack += golden.0 - plain.0;
            self.health += golden.1 - plain.1;
        }
    }

    /// The card its player has: without its damage, what its board lends it, and what it has for this brawl only.
    pub(super) fn as_kept(&self) -> Unit {
        let mut u = Unit { origin: SUMMONED, ..self.exact_copy() };
        u.brawl_over(false);
        u
    }

    /// A dead character as it comes back: undamaged, with everything it had. After a Poison Apple,
    /// which had taken in the Health that its board lends, it gets that Health anew (as the oracle).
    pub(super) fn alive_again(&self) -> Unit {
        let health = self.health + self.absorbed;
        Unit { damage: 0, health, absorbed: 0, dead: false, has_attacked: false, marks: 0, ..*self }
    }

    /// "An exact copy": its own stats, undamaged. What its board lends it stays behind.
    pub(super) fn exact_copy(&self) -> Unit {
        Unit {
            damage: 0,
            aura_attack: 0,
            aura_health: 0,
            absorbed: 0,
            dead: false,
            has_attacked: false,
            marks: 0,
            ticket: 0,
            counts_as: self.tribes,
            ..*self
        }
    }
}
