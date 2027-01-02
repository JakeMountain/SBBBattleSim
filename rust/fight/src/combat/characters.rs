//! What each character does in a fight. *When* things happen, and in which order, is in `combat/mod.rs`, which calls the
//! functions here. The shop side of a character is in `game/characters.rs`.
//!
//! To port a character: docs/CARD-SCHEMA.md. In short: add its arm to the functions for the moments it acts in, then add
//! it to `DONE`. If parity's boards don't notice it, teach `works_on` or `company` what it needs around it.

#![allow(clippy::match_single_binding, clippy::single_match, unused_variables)]

use super::kit::{supported, supports_apply, Kit};
use super::unit::{mark, FROM_INSIDE};
use super::{adjacent, old_rule, Dead, Fight, Grave, Unit, BEHIND, IN_FRONT, SLOTS, SUMMONED};
use crate::cards::{card, keyword, tribe, CardId, Kind, *};
use crate::referee::{Referee, Word};
use crate::rng::Rng;
use arrayvec::ArrayVec;
use std::sync::OnceLock;

/// Characters whose fight behaviour is ported and passes the parity check against the oracle.
#[rustfmt::skip]
pub const DONE: &[CardId] = &[
    // level 2
    C_TINY, C_B_A_A_D_BILLY_GRUFF, C_HAPPY_LITTLE_TREE, C_KITTY_CUTPURSE, C_BABY_DRAGON, C_MAD_MIM, C_BABY_ROOT,
    C_BLACK_CAT, C_BOSSY, C_LONELY_PRINCE, C_WIZARDS_FAMILIAR, C_SHERWOOD_SURESHOT, C_HUMPTY_DUMPTY,
    C_LABYRINTH_MINOTAUR, C_ZEBRACORN, C_CINDER_ELLA, C_BLIND_MOUSE, C_CRAFTY, C_GOLDEN_CHICKEN, C_FROG_PRINCE,
    // level 3
    C_THE_WHITE_STAG, C_BRAVE_PRINCESS, C_PRINCESS_PEEP, C_QUEEN_OF_HEARTS, C_WICKED_WITCH_OF_THE_EAST,
    C_GOOD_WITCH_OF_THE_SOUTH, C_LUCKY, C_SPELL_WEAVER, C_SHADOW_ASSASSIN, C_SLEEPING_PRINCESS, C_DARKWOOD_CREEPER,
    C_OGRE_PRINCESS, C_DUBLY, C_PRIZED_PIG, C_VAIN_PIRE, C_PRINCESS_WIGHT, C_WRETCHED_MUMMY, C_WATER_WRAITH,
    // level 4
    C_JULIET, C_LADY_OF_THE_LAKE, C_SPORKO, C_HEARTWOOD_GUARDIAN, C_THE_CHUPACABRA, C_LIGHTNING_DRAGON,
    C_RIVERWISH_MERMAID, C_MEDUSA, C_BEARDED_VULTURE, C_GREEDY, C_FAIRY_GODMOTHER, C_FRIENDLY_SPIRIT, C_PUFF_PUFF,
    // (Puffy starts with it)
    C_BABY_PUFF_PUFF,
    C_THE_NUTCRACKER, C_HUNGRY_HUNGRY_HIPPOCAMPUS, C_KING_ARTHUR, C_GINGERBREAD_KNIGHT, C_FEASTING_DRAGON, C_AMY,
    C_FANNY,
    // level 5
    C_NIAN_SEA_TERROR, C_LANCELOT, C_ANGRY, C_THREE_BIG_PIGS, C_BABY_BEAR, C_TWEEDLE_DEE, C_BABA_YAGA, C_ROBIN_WOOD,
    // level 6
    C_JORMUNGAND, C_BOOM_HILDA, C_THE_GREEN_KNIGHT, C_LORDY, C_DOOMBREATH, C_HERCULES, C_BURN_BEARD, C_GOOD_BOY,
    C_SCION_OF_THE_STORM, C_ASHWOOD_ELM, C_ONI_TYRANT,
    // (T-05a)
    C_ROMEO, C_COPYCAT, C_TIME_FLIES, C_ROTTEN_APPLETREE, C_SHOULDER_FAERIES, C_BEARSTINE, C_EMPRESS_PEA,
    // (T-05b)
    C_SOUTHERN_SIREN, C_SOLTAK_ANCIENT, C_COURT_WIZARD, C_CUPID, C_ECHOWOOD,
    // (T-05c)
    C_TROJAN_DONKEY, C_WOMBATS_IN_DISGUISE, C_POLYWOGGLE, C_THE_GREAT_PUMPKIN, C_MONSTER_BOOK, C_AON,
    C_CAPTAIN_CROC,
];

/// Cards the shop never offers that a board can hold, with nothing to port: what they do, if anything, comes with the card
/// that makes them. Not in `DONE`, which test boards are drawn from.
#[rustfmt::skip]
pub(super) const TOKENS: &[CardId] = &[
    C_AWOKEN_PRINCESS, C_PIG, C_SHEEP, C_CAT, C_PIGGY, C_TWEEDLE_DUM, C_STATUE, C_GOLDENSTATUE, C_EVILWOLF,
    C_PAPABEAR, C_PAPABEAR_GOLDEN, C_MAMABEAR, C_MAMABEAR_GOLDEN, C_SHEEP_GOLDEN, C_CAT_GOLDEN, C_EVILWOLF_GOLDEN,
    C_PIGGY_GOLDEN,
];

/// What a character on the board changes in the course of a fight, so that a side without one doesn't look for it
/// (`Fight::changed`).
pub(super) mod rule {
    /// Gains are shared: Echowood.
    pub const GAINS: u8 = 1;
    /// Damage is prevented: Soltak Ancient.
    pub const DAMAGE: u8 = 1 << 1;
    /// A death in an attack brings an attack out of turn: Court Wizard.
    pub const BONUS_ATTACKS: u8 = 1 << 2;
}

#[inline]
pub(super) fn changes(id: CardId) -> u8 {
    match id {
        C_ECHOWOOD => rule::GAINS,
        C_SOLTAK_ANCIENT => rule::DAMAGE,
        C_COURT_WIZARD => rule::BONUS_ATTACKS,
        _ => 0,
    }
}

/// The tribe a character's ability works on, so that `boards.rs` can put it to work.
pub fn works_on(id: CardId) -> u16 {
    match id {
        C_BOSSY | C_FANNY | C_LORDY | C_ANGRY | C_DUBLY => tribe::DWARF,
        C_LABYRINTH_MINOTAUR | C_QUEEN_OF_HEARTS | C_WICKED_WITCH_OF_THE_EAST => tribe::EVIL,
        C_ZEBRACORN | C_FAIRY_GODMOTHER | C_GOOD_WITCH_OF_THE_SOUTH | C_GOOD_BOY => tribe::GOOD,
        C_HEARTWOOD_GUARDIAN | C_ASHWOOD_ELM => tribe::TREANT,
        C_THE_CHUPACABRA | C_ONI_TYRANT => tribe::MONSTER,
        C_PUFF_PUFF | C_BABY_PUFF_PUFF => tribe::PUFF,
        C_BEARDED_VULTURE | C_HUNGRY_HUNGRY_HIPPOCAMPUS => tribe::ANIMAL,
        C_KING_ARTHUR | C_COURT_WIZARD => tribe::ROYAL,
        C_BEARSTINE => tribe::ANIMAL,
        C_AON => tribe::MAGE,
        C_THE_GREAT_PUMPKIN => tribe::EVIL,
        _ => !0,
    }
}

/// Who a test board seats beside this character, when what it does needs a certain neighbour.
pub fn company(id: CardId, rng: &mut Rng) -> Option<CardId> {
    const GIVERS: [CardId; 5] = [C_FANNY, C_BOOM_HILDA, C_RIVERWISH_MERMAID, C_THE_WHITE_STAG, C_SPORKO];
    match id {
        C_PUFF_PUFF | C_BABY_PUFF_PUFF => Some(id),
        C_BURN_BEARD | C_DUBLY | C_ECHOWOOD => rng.pick(&GIVERS),
        C_ROMEO => Some(C_JULIET),
        C_AON | C_WIZARDS_FAMILIAR => Some(C_MONSTER_BOOK),
        C_COPYCAT => rng.pick(&[C_BLACK_CAT, C_PRINCESS_PEEP, C_BABY_BEAR, C_WRETCHED_MUMMY]),
        C_BEARSTINE => Some(C_BLACK_CAT),
        C_EMPRESS_PEA => rng.pick(&[C_MAD_MIM, C_BABY_ROOT, C_SPORKO, C_BOOM_HILDA, C_RIVERWISH_MERMAID, C_BABA_YAGA]),
        C_HUNGRY_HUNGRY_HIPPOCAMPUS => rng.pick(&[C_BLACK_CAT, C_PRINCESS_PEEP]),
        _ => None,
    }
}

/// A character with this keyword, for a test board.
pub fn one_with(keyword: u8, rng: &mut Rng) -> Option<CardId> {
    let all: Vec<CardId> = DONE.iter().copied().filter(|&c| card(c).keywords & keyword != 0).collect();
    rng.pick(&all)
}

/// Every character a random summon or transform can pick from: all the shop offers (none is of level 1).
fn all_characters() -> &'static [CardId] {
    static ALL: OnceLock<Vec<CardId>> = OnceLock::new();
    ALL.get_or_init(|| {
        let offered = |&id: &CardId| card(id).kind == Kind::Character && card(id).in_pool && card(id).tier > 1;
        (0..CARDS.len() as CardId).filter(offered).collect()
    })
}

/// How much a quest character has to do.
pub fn quest_length(id: CardId) -> u16 {
    match id {
        C_CINDER_ELLA | C_THE_NUTCRACKER => 4,
        C_BRAVE_PRINCESS => 3,
        C_PRINCESS_WIGHT => 7,
        C_LANCELOT => 1,
        C_HERCULES => 100,
        _ => 0,
    }
}

/// When a Last Breath plays among those of one moment: the ones that summon first, Three Big Pigs' after those, then
/// the rest.
pub(super) fn last_breath_rank(u: &Unit) -> u8 {
    match u.card {
        C_BLACK_CAT | C_PRINCESS_PEEP | C_BABY_BEAR | C_PAPABEAR | C_PAPABEAR_GOLDEN | C_TWEEDLE_DEE | C_ROMEO => 0,
        C_WOMBATS_IN_DISGUISE | C_THE_GREAT_PUMPKIN | C_CAPTAIN_CROC => 0,
        C_THREE_BIG_PIGS => 1,
        _ => 2,
    }
}

/// Has the card a Slay ability of its own? (Brave Princess's lacks the keyword.)
#[inline]
pub(super) fn own_slays(id: CardId) -> bool {
    card(id).keywords & keyword::SLAY != 0 || id == C_BRAVE_PRINCESS
}

/// Has the card something to do after it attacked (`after_attack`)?
pub(super) fn acts_after_attacking(id: CardId) -> bool {
    id == C_COPYCAT
}

/// How many extra times each support applies to this character (Empress Pea: 1, golden 2).
#[inline]
pub(super) fn extra_supports(to: &Unit) -> i32 {
    match to.card {
        C_EMPRESS_PEA => to.times(),
        _ => 0,
    }
}

/// "Your other Dwarves have ...": (tribes it reaches, attack, health). Never the giver itself.
#[inline]
pub(super) fn aura(giver: &Unit) -> (u16, i32, i32) {
    let k = giver.times();
    match giver.card {
        C_BOSSY => (tribe::DWARF, k, k),
        C_LABYRINTH_MINOTAUR => (tribe::EVIL, k, 0),
        C_ZEBRACORN => (tribe::GOOD, 0, k),
        C_FAIRY_GODMOTHER => (tribe::GOOD, 2 * k, 2 * k),
        C_BEARSTINE => (tribe::ANIMAL, 2 * k, 2 * k),
        _ => (0, 0, 0),
    }
}

/// Attack and Health a character lends itself.
#[inline]
pub(super) fn own_bonus(u: &Unit, kit: &Kit) -> i32 {
    let k = u.times();
    match u.card {
        C_CRAFTY => 2 * k * kit.treasure_count,
        C_GINGERBREAD_KNIGHT if kit.health <= 20 => 7 * k,
        C_SCION_OF_THE_STORM => 2 * k * kit.spells_cast,
        _ => 0,
    }
}

/// What it gives the characters it supports, from the back row to the two slots in front: (who, attack, health).
/// Riverwish Mermaid's lent Slay and Baba Yaga's extra Slays are in `refresh_auras`.
#[inline]
pub(super) fn support(giver: &Unit) -> Option<(u16, i32, i32)> {
    let k = giver.times();
    Some(match giver.card {
        C_MAD_MIM => (!0, 3 * k, 0),
        C_BABY_ROOT => (!0, 0, 3 * k),
        C_WICKED_WITCH_OF_THE_EAST => (tribe::EVIL, 3 * k, 2 * k),
        C_GOOD_WITCH_OF_THE_SOUTH => (tribe::GOOD, 2 * k, 3 * k),
        C_LADY_OF_THE_LAKE => (!0, 0, 4 * k),
        C_SPORKO => (!0, 4 * k, 0),
        C_FANNY => (tribe::DWARF, 4 * k, 4 * k),
        C_BABA_YAGA => (!0, 3 * k, 0),
        C_BOOM_HILDA => (!0, 10 * k, 0),
        C_THE_GREEN_KNIGHT => (!0, 0, 10 * k),
        C_RIVERWISH_MERMAID => (!0, 0, 0),
        _ => return None,
    })
}

/// What a bonus of (attack, health) comes to on this character: Dubly doubles it (golden: triples it), Burn Beard
/// adds what it does to his Attack to his Health.
#[inline]
pub(super) fn received(u: &Unit, attack: i32, health: i32) -> (i32, i32) {
    match u.card {
        C_DUBLY => (attack * (1 + u.times()), health * (1 + u.times())),
        C_BURN_BEARD => (attack, health + attack.max(0) * u.times()),
        _ => (attack, health),
    }
}

/// Gold for its owner if it is alive when the fight ends.
pub(super) fn gold_for_surviving(u: &Unit) -> i32 {
    if u.card == C_PRIZED_PIG {
        2 * u.times()
    } else {
        0
    }
}

fn lancelot_is_ready(u: &Unit) -> bool {
    u.card == C_LANCELOT && u.quest > 0 && u.shown_attack().max(u.current_health()) >= 25
}

impl<R: Referee> Fight<'_, R> {
    pub(super) fn check_lancelot(&mut self, side: usize, slot: usize) {
        if self.sides[side].units[slot].as_ref().is_some_and(lancelot_is_ready) {
            self.progress_quest(side, slot, 1);
        }
    }

    pub(super) fn start_effect(&mut self, side: usize, slot: usize) {
        let Some(u) = self.unit(side, slot).copied() else { return };
        let k = u.times();
        match u.card {
            C_HEARTWOOD_GUARDIAN => {
                // (a Support like any other, but for Pup's bonus)
                let reach = supported(slot, self.kits[side].whole_front);
                for to in self.slots(side, |i, t| reach.contains(&i) && t.is(tribe::TREANT)) {
                    let times = supports_apply(&self.sides[side].units[to].unwrap(), &self.kits[side]);
                    self.buff_permanent(side, to, 2 * k * times, 2 * k * times);
                }
            }
            C_LORDY => {
                let dwarves = self.slots(side, |_, t| t.is(tribe::DWARF));
                let bonus = 2 * k * dwarves.len() as i32;
                for to in dwarves {
                    self.buff(side, to, bonus, bonus);
                }
            }
            C_KING_ARTHUR => {
                for to in self.slots(side, |_, t| t.golden && t.is(tribe::ROYAL)) {
                    self.buff_permanent(side, to, 2 * k, 2 * k);
                }
            }
            C_ASHWOOD_ELM => {
                for to in self.slots(side, |_, t| t.is(tribe::TREANT)) {
                    self.buff(side, to, u.current_health() * k, 0);
                }
            }
            C_ROBIN_WOOD => {
                if let Some(to) = self.extreme(1 - side, true) {
                    self.buff(1 - side, to, -7 * k, 0);
                }
                if let Some(to) = self.extreme(side, false) {
                    self.buff(side, to, 7 * k, 0);
                }
            }
            _ => {}
        }
    }

    /// "When I attack", and what reacts to one of its side attacking, before the blows.
    pub(super) fn before_attack(&mut self, side: usize, slot: usize) {
        let Some(attacker) = self.unit(side, slot).copied() else { return };
        if attacker.is(tribe::MONSTER) {
            for oni in self.slots(side, |_, u| u.card == C_ONI_TYRANT) {
                let k = self.sides[side].units[oni].unwrap().times();
                self.acts(side, Some(oni), C_ONI_TYRANT, Word::Other);
                self.buff(side, slot, 13 * k, 13 * k);
                self.done();
            }
        }
        let k = attacker.times();
        match attacker.card {
            C_THE_WHITE_STAG => {
                self.acts(side, Some(slot), C_THE_WHITE_STAG, Word::Other);
                for &to in BEHIND[slot] {
                    self.buff(side, to, 3 * k, 3 * k);
                }
                self.done();
            }
            _ => {}
        }
    }

    /// "When I'm attacked": the character in `slot`, by the other side's in `by`. After `before_attack`.
    pub(super) fn when_attacked(&mut self, side: usize, slot: usize, foe: usize, by: usize) {
        let Some(u) = self.unit(side, slot) else { return };
        match u.card {
            C_ROTTEN_APPLETREE => {
                self.acts(side, Some(slot), C_ROTTEN_APPLETREE, Word::Other);
                self.health_to_one(foe, by, false);
                self.done();
            }
            _ => {}
        }
    }

    /// What the attacker does after all that.
    pub(super) fn just_before_the_blow(&mut self, side: usize, slot: usize, foe: usize, target: usize) {
        let Some((C_MEDUSA, golden)) = self.unit(side, slot).map(|u| (u.card, u.golden)) else { return };
        if self.unit(foe, target).is_some_and(|u| u.card != C_STATUE && u.card != C_GOLDENSTATUE) {
            let id = if golden { C_GOLDENSTATUE } else { C_STATUE };
            self.acts(side, Some(slot), C_MEDUSA, Word::Other);
            self.transform(foe, target, Unit::new(id, false));
            self.done();
        }
    }

    /// "After I attack": the attacker as it was after the blows, dead or not. Name the card in `acts_after_attacking`.
    pub(super) fn after_attack(&mut self, side: usize, slot: usize, attacker: &Unit) {
        match attacker.card {
            C_COPYCAT => {
                self.acts(side, Some(slot), C_COPYCAT, Word::Other);
                self.last_breaths_behind(side, slot, attacker.times());
                self.done();
            }
            _ => {}
        }
    }

    pub(super) fn after_survived_damage(&mut self, side: usize, slot: usize) {
        // (a Creeper killed at the same moment too: what it does for its side ends when it leaves the board)
        for creeper in 0..SLOTS {
            let u = self.sides[side].units[creeper].as_ref();
            if let Some(k) = u.filter(|u| u.card == C_DARKWOOD_CREEPER).map(|u| u.times()) {
                self.acts(side, Some(creeper), C_DARKWOOD_CREEPER, Word::Other);
                self.buff_permanent(side, slot, k, 0);
                self.done();
            }
        }
        let Some(u) = self.unit(side, slot).copied() else { return };
        let k = u.times();
        match u.card {
            C_ANGRY => {
                self.acts(side, Some(slot), C_ANGRY, Word::Other);
                for to in self.slots(side, |_, t| t.is(tribe::DWARF)) {
                    self.buff(side, to, 2 * k, 2 * k);
                }
                self.done();
            }
            C_GREEDY => self.spoils[side].gold += k,
            C_THE_NUTCRACKER => {
                self.acts(side, Some(slot), C_THE_NUTCRACKER, Word::Other);
                self.progress_quest(side, slot, 1);
                self.done();
            }
            // At once if there is room, also in the middle of what hurts several. Else once the deaths of this moment
            // have played out, if one of them left a place (`settle_deaths`).
            C_TROJAN_DONKEY => {
                if self.has_room(side) {
                    self.donkey_summons(side, slot);
                } else {
                    let _ = self.donkeys.try_push((side as u8, slot as u8));
                }
            }
            _ => {}
        }
    }

    /// Its own Slay, once. It may be dead already: then it is off the board, and `attacker` is all there is of it.
    pub(super) fn own_slay(&mut self, side: usize, slot: usize, attacker: &mut Unit, slain: &Unit) {
        let k = attacker.times();
        match attacker.card {
            C_KITTY_CUTPURSE => self.spoils[side].gold += k,
            C_OGRE_PRINCESS => {
                let _ = self.spoils[side].gifts.try_push(attacker.golden);
            }
            C_FEASTING_DRAGON => self.spoils[side].shop_bonus += k,
            C_VAIN_PIRE => self.slayer_gains(side, slot, attacker, (k, k), true),
            C_LANCELOT => {
                self.slayer_gains(side, slot, attacker, (2 * k, 2 * k), true);
                // (a trade counts: 2026-12-16 fight 24, 26/-8 as he died, and the quest was done)
                if attacker.dead && lancelot_is_ready(attacker) {
                    self.progress_slayers_quest(side, attacker);
                }
            }
            C_AON => self.spoils[side].spell_discount += k as u8,
            C_POLYWOGGLE => self.polywoggle_turns(side, slot, attacker),
            C_JORMUNGAND => self.slayer_gains(side, slot, attacker, (20 * k, 20 * k), false),
            C_SOUTHERN_SIREN => {
                let copy = Unit { origin: SUMMONED, doubled: (0, 0), shares: true, ..slain.exact_copy() };
                // (its own Health can be below 1: a Rotten Appletree left it 1, of which a part was lent)
                let arrived = self.summon_as_is(side, slot, &[copy; 2][..k as usize], false, false);
                self.stand_with_one_health(side, &arrived);
            }
            C_THE_CHUPACABRA => {
                for to in self.slots(side, |_, u| u.is(tribe::MONSTER)) {
                    self.buff_permanent(side, to, k, 0);
                }
                self.grow_everywhere(side, tribe::MONSTER, k, 0);
            }
            C_BRAVE_PRINCESS if attacker.quest > 0 => {
                self.progress_slayers_quest(side, attacker);
                if let Some(u) = self.unit(side, slot).filter(|u| u.card == C_BRAVE_PRINCESS) {
                    u.quest = attacker.quest;
                }
            }
            _ => {}
        }
    }

    /// Characters that react to a Slay of their side triggering.
    pub(super) fn slay_watchers(&mut self, side: usize, slot: usize, attacker: &Unit) {
        for w in self.slots(side, |_, u| matches!(u.card, C_SHADOW_ASSASSIN | C_JORMUNGAND)) {
            let watcher = self.sides[side].units[w].unwrap();
            let k = watcher.times();
            self.acts(side, Some(w), watcher.card, Word::Other);
            if watcher.card == C_SHADOW_ASSASSIN {
                self.buff_permanent(side, w, k, 0);
            } else if attacker.dead || w != slot {
                self.buff(side, w, 20 * k, 20 * k);
            }
            self.done();
        }
    }

    /// Characters that react to one of their side dying: `d.unit`, in `d.slot`. `empty`: the slots that were free when it
    /// died. Who stands there now arrived since (Reduplicator, a Last Breath) and hasn't seen it.
    pub(super) fn death_watchers(&mut self, d: &Dead, empty: [bool; SLOTS]) {
        let Dead { side, slot, unit: dead, .. } = d;
        let (side, slot) = (*side, *slot);
        if dead.card == C_JULIET && d.back.is_none() {
            self.remember_juliet(side, dead);
        }
        let watches = |u: &Unit| matches!(u.card, C_QUEEN_OF_HEARTS | C_WATER_WRAITH | C_BEARDED_VULTURE);
        // (a Queen of Hearts counts herself: back from her own death, she sees it. A Vulture watches *others*.)
        let itself = |i: usize, u: &Unit| u.card == C_QUEEN_OF_HEARTS && d.back == Some(i);
        for w in self.slots(side, |i, u| watches(u) && (!empty[i] || itself(i, u))) {
            let watcher = self.sides[side].units[w].unwrap();
            let k = watcher.times();
            self.acts(side, Some(w), watcher.card, Word::Other);
            match watcher.card {
                C_QUEEN_OF_HEARTS if dead.is(tribe::EVIL) => self.buff(side, w, 2 * k, 2 * k),
                C_BEARDED_VULTURE if dead.is(tribe::ANIMAL) => self.buff(side, w, 3 * k, 3 * k),
                C_WATER_WRAITH if adjacent(w, slot) => self.buff_permanent(side, w, k, k),
                _ => {}
            }
            self.done();
        }
    }

    /// Its own Last Breath: `d.unit` died in `d.slot`, with the stats it has here.
    pub(super) fn last_breath(&mut self, d: &Dead) {
        let Dead { side, slot, unit: dead, back } = d;
        let (side, slot) = (*side, *slot);
        let k = dead.times();
        let (attack, health) = (dead.shown_attack(), dead.max_health().max(0));
        match dead.card {
            C_BLACK_CAT => self.summon(side, slot, &[Unit::token(C_CAT, k)]),
            C_PRINCESS_PEEP => self.summon(side, slot, &[Unit::token(C_SHEEP, k); 3]),
            C_THREE_BIG_PIGS => self.summon(side, slot, &[Unit::token(C_PIGGY, 3 * k); 3]),
            C_BABY_BEAR => {
                self.summon(side, slot, &[Unit::new(if dead.golden { C_PAPABEAR_GOLDEN } else { C_PAPABEAR }, false)])
            }
            C_PAPABEAR if !dead.golden => self.summon(side, slot, &[Unit::new(C_MAMABEAR, false)]),
            C_PAPABEAR | C_PAPABEAR_GOLDEN => self.summon(side, slot, &[Unit::new(C_MAMABEAR_GOLDEN, false)]),
            C_TWEEDLE_DEE => {
                let mut dum = Unit::new(C_TWEEDLE_DUM, false);
                self.give(side, &mut dum, health * k, attack * k);
                self.summon(side, slot, &[dum]);
            }
            C_WRETCHED_MUMMY => {
                if let Some(t) = self.random(1 - side, |_, _| true) {
                    self.hurt(1 - side, &[t], attack * k);
                }
            }
            C_FRIENDLY_SPIRIT => {
                if let Some(t) = self.random(side, |i, _| *back != Some(i)) {
                    self.buff(side, t, attack * k, health * k);
                }
            }
            C_GOOD_BOY => {
                for t in self.slots(side, |i, u| u.is(tribe::GOOD) && *back != Some(i)) {
                    self.buff(side, t, attack * k, health * k);
                }
            }
            C_PUFF_PUFF | C_BABY_PUFF_PUFF => {
                for t in self.slots(side, |_, u| u.is(tribe::PUFF)) {
                    self.buff_permanent(side, t, k, k);
                }
                self.grow_everywhere(side, tribe::PUFF, k, k);
            }
            C_LUCKY => {
                let _ = self.spoils[side].discounts.try_push(2 * k as u8);
            }
            C_PRIZED_PIG => self.spoils[1 - side].gold += k,
            C_ROMEO => {
                let Some(juliet) = self.fallen_juliet[side] else { return };
                // (her own stats, as any copy; what the board lends is lent where she arrives)
                let lent = (juliet.aura_attack, juliet.aura_health, juliet.counts_as);
                let mut juliet = Unit { origin: SUMMONED, doubled: (0, 0), ..juliet.exact_copy() };
                if self.sides[side].old_rules & old_rule::JULIET_KEEPS_LENT != 0 {
                    (juliet.attack, juliet.health) = (juliet.attack + lent.0, juliet.health + lent.1);
                    juliet.set_tribes(lent.2);
                }
                juliet.health = juliet.health.max(1);
                self.give(side, &mut juliet, 7 * k, 7 * k);
                self.summon_as_is(side, slot, &[juliet], false, false);
            }
            // Any character of the player's level or lower, no quest and no other Wombats, golden if this one is.
            C_WOMBATS_IN_DISGUISE => {
                if !self.has_room(side) {
                    return;
                }
                let level = self.kits[side].level as u8;
                let fits = |id| {
                    let c = card(id);
                    c.tier <= level && !c.is_quest() && id != C_WOMBATS_IN_DISGUISE
                };
                if let Some(id) = self.random_character(fits) {
                    let mut new = Unit::new(id, dead.golden);
                    self.give(side, &mut new, attack * k, health * k);
                    self.summon(side, slot, &[new]);
                }
            }
            C_THE_GREAT_PUMPKIN => self.pumpkin(d),
            // What it swallowed (golden: all of them, in that order), as it was: the same card, so nothing is added to it.
            C_CAPTAIN_CROC => {
                let back = self.out_of_croc(dead);
                self.summon_as_is(side, slot, &back, false, false);
            }
            C_MONSTER_BOOK => {
                for _ in 0..k {
                    self.cast_random_spell(side, false);
                }
            }
            C_EMPRESS_PEA => {
                let whole = self.kits[side].whole_front;
                let supporting = |from: usize, u: &Unit| {
                    // (Heartwood Guardian's is a Support too, though it only acts at the start)
                    let who = match support(u) {
                        Some((who, ..)) => who,
                        None if u.card == C_HEARTWOOD_GUARDIAN => tribe::TREANT,
                        None => return false,
                    };
                    supported(from, whole).contains(&slot) && (who == !0 || dead.is(who))
                };
                for t in self.slots(side, supporting) {
                    self.buff(side, t, attack * k, health * k);
                }
            }
            _ => {}
        }
    }

    /// Characters that react to their player casting a spell in the brawl.
    pub(super) fn you_cast(&mut self, side: usize, spell: CardId) {
        for w in self.slots(side, |_, u| matches!(u.card, C_SPELL_WEAVER | C_WIZARDS_FAMILIAR | C_CINDER_ELLA)) {
            let watcher = self.sides[side].units[w].unwrap();
            let k = watcher.times();
            self.acts(side, Some(w), watcher.card, Word::Other);
            match watcher.card {
                C_SPELL_WEAVER => self.buff_permanent(side, w, k, 0),
                C_WIZARDS_FAMILIAR => self.buff_permanent(side, w, k, k),
                // (her quest: done in a brawl, it counts after it)
                _ => self.progress_quest(side, w, 1),
            }
            self.done();
        }
        // Each Aon that is there gives each Mage, itself included, +1 Attack for good.
        for aon in self.slots(side, |_, u| u.card == C_AON) {
            let Some(k) = self.unit(side, aon).map(|u| u.times()) else { continue };
            self.acts(side, Some(aon), C_AON, Word::Other);
            for to in self.slots(side, |_, u| u.is(tribe::MAGE)) {
                self.buff_permanent(side, to, k, 0);
            }
            self.done();
        }
    }

    /// One of all the characters the shop can offer, level 1 none of them, that `fits`: each equally likely.
    fn random_character(&mut self, fits: impl Fn(CardId) -> bool) -> Option<CardId> {
        let pool = all_characters().iter().copied();
        let count = pool.clone().filter(|&id| fits(id)).count();
        if count == 0 {
            return None;
        }
        let at = self.referee.nth_card(count, || pool.clone().filter(|&id| fits(id)).collect());
        pool.filter(|&id| fits(id)).nth(at)
    }

    /// Trojan Donkey survived damage. A character of its player's level or lower, golden Donkey: of that level and no
    /// other Donkey. Never golden, never a quest character.
    pub(super) fn donkey_summons(&mut self, side: usize, slot: usize) {
        let Some((golden, C_TROJAN_DONKEY)) = self.unit(side, slot).map(|u| (u.golden, u.card)) else { return };
        if !self.has_room(side) {
            return;
        }
        let level = self.kits[side].level as u8;
        let fits = |id| {
            let c = card(id);
            let of_level = if golden { c.tier == level && id != C_TROJAN_DONKEY } else { c.tier <= level };
            of_level && !c.is_quest()
        };
        self.acts(side, Some(slot), C_TROJAN_DONKEY, Word::Other);
        if let Some(id) = self.random_character(fits) {
            self.summon(side, slot, &[Unit::new(id, false)]);
        }
        self.done();
    }

    /// "Slay: I transform into a character that is one level higher than your hero" (golden: a golden one), for good. It
    /// keeps what it had gained. One that died slaying is the new card in the next shop phase.
    fn polywoggle_turns(&mut self, side: usize, slot: usize, attacker: &Unit) {
        let alive = !attacker.dead;
        // (transformed already: a second Slay finds no Polywoggle)
        if alive && self.unit(side, slot).is_none_or(|u| u.card != C_POLYWOGGLE) {
            return;
        }
        let was = if alive { self.sides[side].units[slot].unwrap() } else { *attacker };
        let level = (self.kits[side].level + 1).min(6) as u8;
        let Some(id) = self.random_character(|id| card(id).tier == level) else { return };
        let base = card(C_POLYWOGGLE).stats(was.golden);
        // The new card with what this one gained: all of it here, only what lasts in the next shop phase.
        let grown = |attack: i32, health: i32| {
            let mut new = Unit::new(id, was.golden);
            new.attack += (attack - base.0).max(0);
            new.health += (health - base.1).max(0);
            (new.origin, new.holds) = (was.origin, was.holds);
            new
        };
        if was.started() {
            let (brawl, if_won) = (was.brawl, was.if_won);
            let mut kept = grown(was.attack - brawl.0 as i32, was.health - brawl.1 as i32);
            // (and what stays if the brawl is won)
            kept.attack += if_won.0 as i32;
            kept.health += if_won.1 as i32;
            (kept.brawl, kept.if_won) = (if_won, if_won);
            let origin = was.origin;
            let spoils = &mut self.spoils[side];
            spoils.becomes.retain(|b| b.0 != origin);
            spoils.becomes.push((origin, kept));
            // (what it gained is in the new card now; what comes from here on is added to it)
            spoils.gained[origin as usize] = (0, 0);
            spoils.quest[origin as usize] = kept.quest;
        }
        if alive {
            let mut new = grown(was.attack, was.health);
            (new.brawl, new.if_won) = (was.brawl, was.if_won);
            self.transform(side, slot, new);
        }
    }

    /// The Great Pumpkin: "for each of your dead Evil characters, summon a random lower level Evil character", one level
    /// lower, a Cat for level 2 (and 1, as the oracle), golden if it is. Itself first, then those that died in its slot,
    /// then the others, each in the order they died and each where it died. With more dead than room, the highest levels
    /// (of one level, the first).
    fn pumpkin(&mut self, d: &Dead) {
        let Dead { side, slot, unit: pumpkin, .. } = d;
        let (side, slot) = (*side, *slot);
        let mut dead: ArrayVec<Grave, { super::GRAVES + 1 }> = ArrayVec::new();
        if pumpkin.is(tribe::EVIL) {
            dead.push(Grave { slot: slot as u8, level: card(pumpkin.card).tier });
        }
        // (not itself twice)
        let mut own = d.back.is_none() && pumpkin.is(tribe::EVIL);
        for &g in &self.graveyard[side] {
            if own && g.slot as usize == slot && g.level == card(pumpkin.card).tier {
                own = false;
                continue;
            }
            dead.push(g);
        }
        let room = self.sides[side].units.iter().filter(|u| u.is_none()).count();
        while dead.len() > room {
            let lowest = dead.iter().map(|g| g.level).min().unwrap();
            let last = dead.iter().rposition(|g| g.level == lowest).unwrap();
            dead.remove(last);
        }
        for in_its_slot in [true, false] {
            for &g in dead.iter().filter(|g| (g.slot as usize == slot) == in_its_slot) {
                if !self.has_room(side) {
                    return;
                }
                let id = if g.level > 2 {
                    self.random_character(|id| {
                        let c = card(id);
                        c.tier == g.level - 1 && c.tribes & tribe::EVIL != 0 && id != C_THE_GREAT_PUMPKIN
                    })
                } else {
                    Some(C_CAT)
                };
                if let Some(id) = id {
                    self.summon(side, g.slot as usize, &[Unit::new(id, pumpkin.golden)]);
                }
            }
        }
    }

    /// What comes out of a Captain Croc. It is one card however many Crocs refer to it, the one it is in and every copy
    /// made of that one: it keeps the stats that last, as they are by then, also what it gained for good since it first
    /// came out. What it has for this brawl only comes out of its own Croc alone. (Player.log 2026-12-23, fight 30.)
    #[cold]
    fn out_of_croc(&self, croc: &Unit) -> ArrayVec<Unit, SLOTS> {
        let Some(first) = (croc.holds as usize).checked_sub(1) else { return ArrayVec::new() };
        let count = if croc.golden { 1 + croc.holds_more as usize } else { 1 };
        let held = self.inside.iter().enumerate().skip(first).take(count.min(SLOTS));
        held.map(|(i, u)| {
            let mut out = Unit { doubled: (0, 0), shares: croc.shares, origin: SUMMONED, ..u.exact_copy() };
            if croc.shares {
                out.brawl_over(false);
            } else if i < (SUMMONED - FROM_INSIDE) as usize {
                out.origin = FROM_INSIDE + i as u8;
            }
            out
        })
        .collect()
    }

    /// Characters that react after the hero, the treasures and `on_summon`, and the "when I'm summoned" of those that
    /// arrived. `returned`: they are back from the dead, so their own doesn't play.
    pub(super) fn on_summon_last(&mut self, side: usize, arrived: &[usize], returned: bool) {
        // Shoulder Faeries take their stats as they are summoned; all of them before any Bearstine doubles.
        for &at in arrived.iter().filter(|_| !returned) {
            if self.unit(side, at).is_some_and(|u| u.card == C_SHOULDER_FAERIES) {
                self.acts(side, Some(at), C_SHOULDER_FAERIES, Word::Other);
                self.faeries_arrive(side, at);
                self.done();
            }
        }
        for bear in self.slots(side, |_, u| u.card == C_BEARSTINE) {
            let k = self.sides[side].units[bear].unwrap().times();
            for &at in arrived.iter().filter(|&&at| at != bear) {
                let Some(u) = self.unit(side, at).filter(|u| u.is(tribe::ANIMAL)) else { continue };
                // (what a Bearstine gave it before isn't doubled again)
                let attack = (u.shown_attack() - u.doubled.0) * k;
                let health = (u.current_health() - u.doubled.1) * k;
                u.doubled = (u.doubled.0 + attack, u.doubled.1 + health);
                self.acts(side, Some(bear), C_BEARSTINE, Word::Other);
                self.buff(side, at, attack, health);
                self.done();
            }
        }
    }

    /// "I have the Attack of your strongest Evil character and the Health of your healthiest Good character" (golden:
    /// double): that instead of its printed stats. What it has gained besides stays.
    fn faeries_arrive(&mut self, side: usize, at: usize) {
        let k = self.sides[side].units[at].unwrap().times();
        let (mut evil, mut good) = (0, 0);
        for u in self.sides[side].units.iter().flatten().filter(|u| !u.dead) {
            if u.is(tribe::EVIL) {
                evil = evil.max(u.shown_attack());
            }
            if u.is(tribe::GOOD) {
                good = good.max(u.current_health());
            }
        }
        let printed = card(C_SHOULDER_FAERIES).stats(false);
        let instead = |best: i32, printed: i32| if best > 0 { (best - printed) * k } else { 0 };
        self.buff(side, at, instead(evil, printed.0), instead(good, printed.1));
    }

    /// Copycat: the Last Breaths of the characters behind slot `slot`, `times` times over. They stay where they are.
    fn last_breaths_behind(&mut self, side: usize, slot: usize, times: i32) {
        let behind: ArrayVec<(usize, Unit), 2> = BEHIND[slot]
            .iter()
            .filter_map(|&at| self.unit(side, at).filter(|u| u.last_breaths()).map(|u| (at, *u)))
            .collect();
        for _ in 0..times {
            let mut last = None;
            for &(at, then) in &behind {
                // (one that died of what the others set off still has its turn, as it was)
                let now = self.unit(side, at).filter(|u| u.card == then.card).map(|u| *u);
                let d = Dead { side, slot: at, unit: now.unwrap_or(then), back: now.map(|_| at) };
                self.last_breaths(&d);
                last = Some(d);
            }
            // (they are Last Breaths like any others: Muerte doubles one of them)
            if let (Some(hero), Some(d)) = (self.kits[side].hero(), last) {
                self.last_breaths_over(hero, &d);
            }
        }
    }

    /// Echowood: "When another one of your characters gains Attack or Health during a brawl, so do I" (golden: twice as
    /// much). `who`: the one that gained it. What a character loses, it doesn't. What an Echowood gains this way
    /// isn't shared again.
    #[cold]
    pub(super) fn share_gain(&mut self, side: usize, who: Option<usize>, gained: (i32, i32)) {
        let (attack, health) = (gained.0.max(0), gained.1.max(0));
        for (at, u) in self.sides[side].units.iter_mut().enumerate() {
            if let Some(u) = u.as_mut().filter(|u| u.card == C_ECHOWOOD && who != Some(at)) {
                let k = u.times();
                u.gain_this_brawl(attack * k, health * k);
            }
        }
    }

    /// Soltak Ancient: "Prevent all damage to characters behind me, except for when they are attacking." One that dies of
    /// the same moment's damage still does: it leaves the board with its deaths.
    #[cold]
    pub(super) fn behind_a_soltak(&self, side: usize, slot: usize) -> bool {
        IN_FRONT[slot].iter().any(|&i| self.sides[side].units[i].is_some_and(|u| u.card == C_SOLTAK_ANCIENT))
    }

    /// Court Wizard: "When one of your Royals is attacked and killed, I make a bonus attack." Attacked: everyone the attack
    /// hits, whatever kills them before it has played out. `empty`: the slots that were free when they died. A Wizard that
    /// arrived since hasn't seen it, unless it died with them and is back (Phoenix Feather).
    #[cold]
    pub(super) fn note_bonus_attacks(&mut self, dead: &[Dead], empty: [[bool; SLOTS]; 2]) {
        for d in dead.iter().filter(|d| d.unit.marks & mark::ATTACKED != 0 && d.unit.is(tribe::ROYAL)) {
            for at in 0..SLOTS {
                let back = || dead.iter().any(|other| other.side == d.side && other.back == Some(at));
                let wizard = self.sides[d.side].units[at].is_some_and(|u| u.card == C_COURT_WIZARD);
                if wizard && (!empty[d.side][at] || back()) {
                    self.follow_up(d.side, at, 1 - d.side);
                }
            }
        }
    }

    /// Romeo brings back the dead Juliet with the most Attack.
    fn remember_juliet(&mut self, side: usize, juliet: &Unit) {
        let key = |u: &Unit| (u.shown_attack(), u.current_health());
        if self.fallen_juliet[side].is_none_or(|best| key(juliet) > key(&best)) {
            self.fallen_juliet[side] = Some(*juliet);
        }
    }

    /// Characters that react to their side summoning.
    pub(super) fn on_summon(&mut self, side: usize, arrived: &[usize]) {
        for hippo in self.slots(side, |_, u| u.card == C_HUNGRY_HUNGRY_HIPPOCAMPUS) {
            let animal = |&&i: &&usize| i != hippo && self.sides[side].units[i].is_some_and(|u| u.is(tribe::ANIMAL));
            let animals = arrived.iter().filter(animal).count();
            let k = self.sides[side].units[hippo].unwrap().times();
            self.acts(side, Some(hippo), C_HUNGRY_HUNGRY_HIPPOCAMPUS, Word::Other);
            self.buff_permanent(side, hippo, 0, 2 * k * animals as i32);
            self.done();
        }
    }
}
