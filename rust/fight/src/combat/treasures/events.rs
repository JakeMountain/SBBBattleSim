//! Treasures that do something at a moment of the fight ("At the start of each brawl", "When a character dies").
//!
//! To port one: an arm in the function for its moment, its types in `works_on` if it only works on some, and its name in
//! `DONE`. docs/CARD-SCHEMA.md has the whole procedure and the functions you can use.
//!
//! In every function `h.id` is the treasure and `h.times` how often it does what it does (2 with a Mimic): multiply a
//! number by it, or repeat the effect if each time picks at random or can kill. `side` is its owner, `1 - side` the
//! other side.

#![allow(clippy::match_single_binding, clippy::single_match, unused_variables)]

use crate::cards::{card, tribe, CardId, *};
use crate::combat::kit::Held;
use crate::combat::unit::mark;
use crate::combat::{Dead, Fight, Unit, BEHIND, SLOTS, SUMMONED};
use crate::referee::Referee;
use arrayvec::ArrayVec;

/// Ported, and passing the parity check against the oracle.
#[rustfmt::skip]
pub const DONE: &[CardId] = &[
    T_JACKS_JUMPING_BEANS, T_SPEAR_OF_ACHILLES, T_BAD_MOON, T_CURSED_THRONE, T_RING_OF_THUNDER, T_COIN_OF_CHARON,
    T_PHOENIX_FEATHER, T_DRACULAS_SABER, T_REDUPLICATOR, T_IVORY_OWL, T_UGLY_GOSLING_HELM,
    T_THE_ROUND_TABLE, T_RING_OF_METEORS,
    T_MONSTER_MANUAL, T_ANCIENT_SARCOPHAGUS, T_MIRROR_MIRROR,
    T_SUMMONING_PORTAL, T_BOUNTY_BOARD, T_GLOVES_OF_THIEVING, T_AMBROSIA,
    T_DECK_OF_MANY_THINGS, T_THE_9TH_BOOK_OF_MERLIN,
];

/// The types of characters it works on. 0: any.
pub(super) fn works_on(id: CardId) -> u16 {
    match id {
        T_CURSED_THRONE => tribe::ROYAL,
        T_THE_9TH_BOOK_OF_MERLIN => tribe::MAGE,
        T_MONSTER_MANUAL => tribe::MONSTER,
        T_ANCIENT_SARCOPHAGUS => tribe::EVIL,
        _ => 0,
    }
}

impl<R: Referee> Fight<'_, R> {
    /// At the start of the brawl. When, among everything else that acts then, is in `kit::start_step`.
    pub(in crate::combat) fn treasure_start(&mut self, h: Held, side: usize) {
        match h.id {
            // The character in the last slot, for this brawl. Once, with a Mimic too.
            T_AMBROSIA => {
                if let Some(u) = self.unit(side, SLOTS - 1) {
                    u.upgrade();
                    self.refresh(side);
                }
            }
            T_DECK_OF_MANY_THINGS => {
                for _ in 0..h.times {
                    self.cast_random_spell(side, true);
                }
            }
            T_JACKS_JUMPING_BEANS => {
                for _ in 0..h.times {
                    if let Some(to) = self.random(side, |_, _| true) {
                        self.buff(side, to, 4, 4);
                    }
                }
            }
            T_IVORY_OWL => {
                for _ in 0..h.times {
                    for to in self.slots(side, |_, _| true) {
                        self.buff_permanent(side, to, 2, 2);
                    }
                }
            }
            // The one with the lowest Attack, of those the cheapest, chosen anew each time.
            T_UGLY_GOSLING_HELM => {
                for _ in 0..h.times {
                    if let Some(to) = self.extreme(side, false) {
                        self.buff(side, to, 10, 10);
                    }
                }
            }
            // What each gets is settled before any of them gets it.
            T_THE_ROUND_TABLE => {
                for _ in 0..h.times {
                    let mut gains: ArrayVec<(usize, i32, i32), SLOTS> = ArrayVec::new();
                    for (to, u) in self.sides[side].units.iter().enumerate() {
                        if let Some(u) = u.filter(|u| !u.dead) {
                            let (attack, health) = (u.shown_attack(), u.current_health());
                            let both = attack.max(health);
                            gains.push((to, both - attack, both - health));
                        }
                    }
                    for (to, attack, health) in gains {
                        self.buff(side, to, attack, health);
                    }
                }
            }
            // Both sides, its own included.
            T_RING_OF_METEORS => {
                for _ in 0..h.times {
                    for s in [side, 1 - side] {
                        for to in self.slots(s, |_, _| true) {
                            self.damage(s, to, 1);
                        }
                    }
                    self.settle_deaths(None);
                }
            }
            // Its front row as it is now is who it brings back.
            T_MIRROR_MIRROR => {
                for to in self.slots(side, |i, _| i < 4) {
                    self.sides[side].units[to].as_mut().unwrap().marks |= mark::MIRRORED;
                }
            }
            _ => {}
        }
    }

    /// Its side's character in `slot` is about to attack.
    pub(in crate::combat) fn treasure_before_attack(&mut self, h: Held, side: usize, slot: usize) {
        match h.id {
            T_SPEAR_OF_ACHILLES => self.buff(side, slot, 7 * h.times, 7 * h.times),
            _ => {}
        }
    }

    /// The Slay that it gives characters ("Your Royals have Slay: ..."): the attacker killed something. Which characters
    /// have it is in `Kit::gives`. The attacker may be dead: use `slayer_gains`.
    pub(in crate::combat) fn treasure_slay(&mut self, h: Held, side: usize, slot: usize, attacker: &mut Unit) {
        match h.id {
            T_CURSED_THRONE => self.slayer_gains(side, slot, attacker, (h.times, h.times), true),
            _ => {}
        }
    }

    /// A Slay ability of its side triggered. The attacker may be dead: use `slayer_gains`.
    pub(in crate::combat) fn treasure_slayed(&mut self, h: Held, side: usize, slot: usize, attacker: &mut Unit) {
        match h.id {
            T_BAD_MOON => self.slayer_gains(side, slot, attacker, (h.times, 2 * h.times), true),
            T_BOUNTY_BOARD => self.spoils[side].gold += h.times,
            _ => {}
        }
    }

    /// One of its side's characters died: `d.unit`, in `d.slot`. It is off the board. When, among everything else that
    /// reacts to a death, is in `kit::death_step`.
    pub(in crate::combat) fn treasure_friend_died(&mut self, h: Held, d: &mut Dead) {
        let side = d.side;
        match h.id {
            T_RING_OF_THUNDER => {
                for &to in BEHIND[d.slot] {
                    self.buff(side, to, h.times, h.times);
                }
            }
            T_COIN_OF_CHARON => {
                if card(d.unit.card).tier >= 2 && self.once(side, h.id) {
                    self.dead_gains(d, 4 * h.times, 4 * h.times);
                }
            }
            T_MONSTER_MANUAL => {
                if d.unit.is(tribe::MONSTER) {
                    self.dead_gains(d, 2 * h.times, 0);
                }
            }
            T_ANCIENT_SARCOPHAGUS => {
                if d.unit.is(tribe::EVIL) {
                    for _ in 0..h.times {
                        if let Some(to) = self.random(1 - side, |_, _| true) {
                            self.hurt(1 - side, &[to], 3);
                        }
                    }
                }
            }
            // A new 1/1 card of the same kind, never upgraded, with no quest left to do.
            T_MIRROR_MIRROR => {
                if d.unit.marks & mark::MIRRORED != 0 {
                    let copy = Unit { cost: d.unit.cost, quest: 0, ..Unit::token(d.unit.card, 1) };
                    for _ in 0..h.times {
                        self.summon(side, d.slot, &[copy]);
                    }
                }
            }
            T_PHOENIX_FEATHER => {
                let highest =
                    self.sides[side].units.iter().flatten().filter(|u| !u.dead).map(|u| u.shown_attack()).max();
                if highest.is_some_and(|a| a > d.unit.shown_attack()) || !self.once(side, h.id) {
                    return;
                }
                if d.unit.card == C_HUMPTY_DUMPTY {
                    return; // (can't be put together again)
                }
                // (it is still the one Mirror Mirror marked; further copies are not)
                // (no longer one of the dead)
                if d.unit.is(tribe::EVIL) {
                    let level = card(d.unit.card).tier;
                    let own = |g: &crate::combat::Grave| g.slot as usize == d.slot && g.level == level;
                    if let Some(at) = self.graveyard[side].iter().rposition(own) {
                        self.graveyard[side].remove(at);
                    }
                }
                let back = Unit { marks: d.unit.marks & mark::MIRRORED, ..d.unit.alive_again() };
                let arrived = self.summon_as_is(side, d.slot, &[back], true, true);
                self.stand_with_one_health(side, &arrived);
                d.back = arrived.first().copied();
                // The further copies are of the one that is back, with what it got for coming back (Geppetto).
                let mut copy = Unit { origin: SUMMONED, marks: 0, shares: true, ..back };
                if let Some(first) = d.back.and_then(|at| self.sides[side].units[at]) {
                    copy.attack += i32::from(first.brawl.0 - back.brawl.0);
                    copy.health += i32::from(first.brawl.1 - back.brawl.1);
                    copy.brawl = first.brawl;
                    copy.doubled = first.doubled;
                }
                for _ in 1..h.times {
                    // (a copy of it: in its own slot, it is lent what that slot lends)
                    let arrived = self.summon_as_is(side, d.slot, &[copy], true, false);
                    self.stand_with_one_health(side, &arrived);
                }
            }
            _ => {}
        }
    }

    /// One of the other side's characters died: `d.unit`, in `d.slot` of side `d.side`. It is off the board.
    pub(in crate::combat) fn treasure_foe_died(&mut self, h: Held, side: usize, d: &mut Dead) {
        match h.id {
            T_DRACULAS_SABER => {
                for to in self.slots(side, |_, _| true) {
                    self.buff(side, to, h.times, h.times);
                }
            }
            // The first of them: an exact copy for the hand, as it was without what was for this brawl only.
            T_GLOVES_OF_THIEVING => {
                if self.once(side, h.id) {
                    for _ in 0..h.times {
                        self.spoils[side].cards.push(d.unit.as_kept());
                    }
                }
            }
            _ => {}
        }
    }

    /// The Last Breath that it gives characters ("Your Mages have Last Breath: ..."): `d.unit` died in `d.slot`. Which
    /// characters have it is in `Kit::gives`.
    pub(in crate::combat) fn treasure_last_breath(&mut self, h: Held, d: &Dead) {
        match h.id {
            T_THE_9TH_BOOK_OF_MERLIN => {
                for _ in 0..h.times {
                    self.cast_random_spell(d.side, false);
                }
            }
            _ => {}
        }
    }

    /// Its side summoned characters: they stand in the slots `arrived`.
    pub(in crate::combat) fn treasure_summoned(&mut self, h: Held, side: usize, arrived: &[usize]) {
        match h.id {
            // Each one gets 2 for every character summoned so far, itself included. (A Mimic makes that 3, not 4:
            // the oracle's numbers.)
            T_SUMMONING_PORTAL => {
                for &to in arrived {
                    let count = self.tally(side, h.id);
                    *count += 1;
                    let gain = *count * (1 + h.times);
                    self.buff(side, to, gain, gain);
                }
            }
            T_REDUPLICATOR => {
                let Some(first) = self.unit(side, arrived[0]).map(|u| u.exact_copy()) else { return };
                if self.has_room(side) && self.once(side, h.id) {
                    for _ in 0..h.times {
                        self.summon_as_is(
                            side,
                            arrived[0],
                            &[Unit { origin: SUMMONED, shares: true, ..first }],
                            false,
                            false,
                        );
                    }
                }
            }
            _ => {}
        }
    }
}
