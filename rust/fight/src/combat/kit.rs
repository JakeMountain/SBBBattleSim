//! What a side brings to a fight besides its characters: its hero, its treasures and its counters. And the cards that
//! change how the rules themselves work, all of them in this one file: what doubles a treasure, what makes a character
//! count as another type, what changes supports, what gives other characters a Slay or a Last Breath, who attacks first,
//! and in which order cards act at one moment. It covers every card of the game, so porting a card rarely needs a
//! change here.

use super::treasures::bonuses;
use super::{characters, heroes, treasures, Side, Unit, SLOTS};
use crate::cards::{card, keyword, tribe, CardId, *};
use arrayvec::ArrayVec;

/// Cards that only change rules, so this file is their whole fight half.
#[rustfmt::skip]
pub const DONE: &[CardId] = &[
    T_MIMIC, T_THE_WORLD_TREE, T_EVIL_EYE, T_HORN_OF_OLYMPUS, T_HERMES_SANDALS,
    H_CELESTIAL_TIGER, H_BEAUTY, H_PUP_THE_MAGIC_DRAGON,
];

/// A hero without an ability in fights: what a player who is out of the game (a ghost) fights with.
pub const NO_HERO: CardId = H_GWEN;

/// Is this card in one of the lists? Looked up in every fight, so worked out when the engine is compiled.
pub const fn listed(lists: &[&[CardId]]) -> [bool; CARDS.len()] {
    let mut out = [false; CARDS.len()];
    let mut i = 0;
    while i < lists.len() {
        let mut j = 0;
        while j < lists[i].len() {
            out[lists[i][j] as usize] = true;
            j += 1;
        }
        i += 1;
    }
    out
}

/// The heroes and treasures that act in fights and are here. The others do nothing here.
static ACTS: [bool; CARDS.len()] = listed(&[DONE, treasures::bonuses::DONE, treasures::events::DONE, heroes::DONE]);
/// Those that may lend stats.
static LENDS: [bool; CARDS.len()] = listed(&[bonuses::DONE, heroes::DONE]);

/// A treasure or hero as it acts: `times` is how often it does what it does, for a treasure that is doubled.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Held {
    pub id: CardId,
    pub times: i32,
    pub hero: bool,
}

/// How often a treasure does what it does: once, once more for each Mimic beside it, and once more with Celestial Tiger if
/// it is of level 2 or 3. These add up (Hatball: with both, three times).
pub fn times(hero: CardId, treasures: &[CardId], which: usize) -> i32 {
    let mimics = treasures.iter().enumerate().filter(|&(i, &t)| i != which && t == T_MIMIC).count();
    let tiger = hero == H_CELESTIAL_TIGER && (2..=3).contains(&card(treasures[which]).tier);
    1 + mimics as i32 + tiger as i32
}

/// The hero and treasures of `acts`, the hero first, with how often each acts.
pub fn held(hero: CardId, treasures: &[CardId], acts: &[bool; CARDS.len()]) -> ArrayVec<Held, 4> {
    let mut out = ArrayVec::new();
    if acts[hero as usize] {
        out.push(Held { id: hero, times: 1, hero: true });
    }
    for (i, &id) in treasures.iter().enumerate() {
        if acts[id as usize] {
            out.push(Held { id, times: times(hero, treasures, i), hero: false });
        }
    }
    out
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Shifts {
    world_tree: bool,
    throne: bool,
    heartwood: bool,
    crown: bool,
    beauty: bool,
}

impl Shifts {
    fn note(&mut self, id: CardId) {
        match id {
            T_THE_WORLD_TREE => self.world_tree = true,
            T_CURSED_THRONE => self.throne = true,
            T_CORRUPTED_HEARTWOOD => self.heartwood = true,
            T_CROWN_OF_ATLAS => self.crown = true,
            H_BEAUTY => self.beauty = true,
            _ => {}
        }
    }

    /// In order: The World Tree, Cursed Throne, the two that turn Animals (both at once: Good and Evil, a
    /// ruling), and Beauty last.
    fn types(self, own: u16) -> u16 {
        let Shifts { world_tree, throne, heartwood, crown, beauty } = self;
        const BOTH: u16 = tribe::GOOD | tribe::EVIL;
        let mut t = own;
        if world_tree {
            t = (1 << tribe::COUNT) - 1;
        }
        if throne && t & tribe::ROYAL != 0 {
            t |= tribe::MONSTER;
        }
        let crown = crown && t & tribe::ANIMAL != 0;
        let heartwood = heartwood && t & (tribe::ANIMAL | tribe::TREANT) != 0;
        match (crown, heartwood) {
            (true, true) => t |= BOTH,
            (true, false) => t = t & !BOTH | tribe::GOOD,
            (false, true) => t = t & !BOTH | tribe::EVIL,
            _ => {}
        }
        if beauty {
            t |= BOTH;
        }
        t
    }
}

/// The types a character counts as with this hero and these treasures, in the shop as in a fight.
pub fn types_with(hero: CardId, treasures: &[CardId], own: u16) -> u16 {
    let mut shifts = Shifts::default();
    shifts.note(hero);
    treasures.iter().for_each(|&t| shifts.note(t));
    shifts.types(own)
}

/// Made when a fight starts, and kept until it ends.
#[derive(Clone, Debug, Default)]
pub struct Kit {
    pub(super) held: ArrayVec<Held, 4>,
    lenders: ArrayVec<Held, 4>,
    /// The side's level and the hero's Health.
    pub level: i32,
    pub health: i32,
    /// How many treasures it has, those without a fight half included (Crafty).
    pub treasure_count: i32,
    /// Spells cast this game (Scion of the Storm) and Royals upgraded this game (Mihri).
    pub spells_cast: i32,
    pub royals_upgraded: i32,
    /// The board as the fight started: how many characters, and how many of them Evil and Good.
    pub size: usize,
    pub evil: usize,
    pub good: usize,
    /// Each support applies once more for each of these (Evil Eye).
    extra_supports: i32,
    /// Supports reach the whole front row (Horn of Olympus).
    pub(super) whole_front: bool,
    /// What each support gives on top (Pup).
    support_bonus: (i32, i32),
    /// What the other side's treasures lend this side's characters (Eye of Ares).
    from_foe: (i32, i32),
    /// What changes types on this side.
    shifts: Shifts,
    gives_keywords: bool,
    /// The steps (`death_step`) at which one of its heroes or treasures may react to a death: one bit each.
    pub(super) death_steps: u8,
    /// A number a card keeps during the fight: `Fight::tally`.
    pub(super) tallies: ArrayVec<(CardId, i32), 8>,
}

impl Kit {
    /// The kit of `side`, against `foe` if the fight is on.
    pub fn new(side: &Side, foe: Option<&Side>) -> Kit {
        let mut kit = Kit {
            level: side.level as i32,
            health: side.health,
            treasure_count: side.treasures.len() as i32,
            spells_cast: side.spells_cast as i32,
            royals_upgraded: side.royals_upgraded as i32,
            ..Kit::default()
        };
        if !ACTS[side.hero as usize] && side.treasures.is_empty() && foe.is_none_or(|f| f.treasures.is_empty()) {
            return kit; // (nothing that acts: the rest would find nothing)
        }
        kit.held = held(side.hero, &side.treasures, &ACTS);
        for h in kit.held.clone() {
            kit.death_steps |= 1 << death_step(h.id);
            kit.shifts.note(h.id);
            if LENDS[h.id as usize] {
                kit.lenders.push(h);
            }
            match h.id {
                T_EVIL_EYE => kit.extra_supports += h.times,
                T_HORN_OF_OLYMPUS => kit.whole_front = true,
                H_PUP_THE_MAGIC_DRAGON => kit.support_bonus = (2, 1),
                T_CURSED_THRONE | T_THE_9TH_BOOK_OF_MERLIN | H_SAD_DRACULA | H_TROPHY_HUNTER => {
                    kit.gives_keywords = true
                }
                _ => {}
            }
        }
        for (i, &id) in foe.iter().flat_map(|f| f.treasures.iter().enumerate()) {
            if ACTS[id as usize] {
                let foe = foe.unwrap();
                let (attack, health) = bonuses::lends_foe(id);
                let k = times(foe.hero, &foe.treasures, i);
                kit.from_foe.0 += attack * k;
                kit.from_foe.1 += health * k;
            }
        }
        if !kit.lenders.is_empty() {
            for u in side.units.iter().flatten() {
                let types = kit.types(u.tribes);
                kit.size += 1;
                kit.evil += (types & tribe::EVIL != 0) as usize;
                kit.good += (types & tribe::GOOD != 0) as usize;
            }
        }
        kit
    }

    /// The hero, if it does anything in fights.
    #[inline]
    pub(super) fn hero(&self) -> Option<Held> {
        self.held.first().copied().filter(|h| h.hero)
    }

    /// The treasures that do something in fights, in the order of their slots.
    #[inline]
    pub(super) fn treasures(&self) -> impl Iterator<Item = Held> + 'static {
        let hero = self.hero().is_some() as usize;
        self.held.clone().into_iter().skip(hero)
    }

    pub(super) fn has(&self, id: CardId) -> bool {
        self.held.iter().any(|h| h.id == id)
    }

    /// The number this card keeps (`Fight::tally` changes it).
    pub fn tally(&self, id: CardId) -> i32 {
        self.tallies.iter().find(|t| t.0 == id).map_or(0, |t| t.1)
    }

    /// The types a character of these types counts as on this side.
    #[inline]
    pub fn types(&self, own: u16) -> u16 {
        if self.shifts == Shifts::default() {
            own
        } else {
            self.shifts.types(own)
        }
    }

    /// The types a character has by itself, from those the game shows: what this side makes of the shown
    /// types is taken back, or if they show it all already, what it makes of the card's printed types.
    pub(super) fn own_types(&self, u: &Unit) -> u16 {
        let shown = self.types(u.tribes);
        let from = if shown == u.tribes { card(u.card).tribes } else { u.tribes };
        let (added, removed) = (self.types(from) & !from, from & !self.types(from));
        shown & !added | removed
    }

    /// Does this treasure or hero give the character in slot `at` a Slay or a Last Breath?
    pub(super) fn gives(&self, id: CardId, u: &Unit, at: usize) -> u8 {
        match id {
            T_CURSED_THRONE if u.is(tribe::ROYAL) => keyword::SLAY,
            H_SAD_DRACULA if at == 0 => keyword::SLAY,
            H_TROPHY_HUNTER if u.last_breaths() => keyword::SLAY,
            T_THE_9TH_BOOK_OF_MERLIN if u.is(tribe::MAGE) => keyword::LAST_BREATH,
            _ => 0,
        }
    }
}

/// Works out from scratch what the board, the hero and the treasures lend each character: types, stats, abilities.
/// True if one died of it: a bonus that ended was all that kept it alive.
pub(super) fn refresh_auras(units: &mut [Option<Unit>; SLOTS], kit: &Kit) -> bool {
    // (compiled twice, because it runs most often of all: without a treasure or hero that acts it skips what they need)
    if kit.held.is_empty() && kit.from_foe == (0, 0) {
        work_out_lent::<false>(units, kit)
    } else {
        work_out_lent::<true>(units, kit)
    }
}

#[inline(always)]
fn work_out_lent<const HELD: bool>(units: &mut [Option<Unit>; SLOTS], kit: &Kit) -> bool {
    let mut died = false;
    let mut lent = [if HELD { kit.from_foe } else { (0, 0) }; SLOTS];
    let mut river = [[0u8; 2]; SLOTS];
    let mut extra = [0u8; SLOTS];
    for u in units.iter_mut().flatten() {
        u.counts_as = if HELD { kit.types(u.tribes) } else { u.tribes };
    }
    for from in 0..SLOTS {
        let Some(giver) = &units[from] else { continue };
        // Auras: (types they reach, attack, health), never the giver itself.
        let aura = characters::aura(giver);
        if aura.0 != 0 {
            for to in 0..SLOTS {
                if to != from && units[to].as_ref().is_some_and(|u| u.is(aura.0)) {
                    lent[to].0 += aura.1;
                    lent[to].1 += aura.2;
                }
            }
        }
        // What a character lends itself.
        let own = characters::own_bonus(giver, kit);
        lent[from].0 += own;
        lent[from].1 += own;
        // Supports: from the back row, to the two slots in front.
        let reach = supported(from, HELD && kit.whole_front);
        if reach.is_empty() {
            continue;
        }
        let Some((who, attack, health)) = characters::support(giver) else { continue };
        for &to in reach {
            let Some(u) = units[to].as_ref().filter(|u| who == !0 || u.is(who)) else { continue };
            let times = supports_apply(u, kit);
            lent[to].0 += times * (attack + kit.support_bonus.0);
            lent[to].1 += times * (health + kit.support_bonus.1);
            match giver.card {
                C_RIVERWISH_MERMAID => river[to][giver.golden as usize] += times as u8,
                C_BABA_YAGA => extra[to] += (times * giver.times()) as u8,
                _ => {}
            }
        }
    }
    for slot in 0..SLOTS {
        let Some(u) = &mut units[slot] else { continue };
        u.river = river[slot];
        u.extra_slays = extra[slot];
        u.lent_keywords = if river[slot] == [0, 0] { 0 } else { keyword::SLAY };
        if HELD && kit.gives_keywords {
            // (the hero last: a Last Breath from the 9th Book is a Slay with Trophy Hunter)
            for h in kit.held.iter().rev() {
                u.lent_keywords |= kit.gives(h.id, u, slot);
            }
        }
        for h in kit.lenders.iter().filter(|_| HELD) {
            let (attack, health) =
                if h.hero { heroes::lends(h.id, u, slot, kit) } else { bonuses::lends(h.id, u, slot, kit) };
            lent[slot].0 += h.times * attack;
            lent[slot].1 += h.times * health;
        }
        let (attack, mut health) = u.received(lent[slot].0, lent[slot].1);
        if u.absorbed != 0 {
            u.absorbed = u.absorbed.min(health);
            health -= u.absorbed;
        }
        // A bonus that ends lowers the maximum, not the current Health, unless that is now above the maximum.
        let lost = u.aura_health - health;
        u.aura_attack = attack;
        u.aura_health = health;
        if lost > 0 {
            u.damage -= u.damage.min(lost);
            // (only possible for one whose own Health a Rotten Appletree took)
            if u.current_health() <= 0 && !u.dead {
                u.dead = true;
                died = true;
            }
        }
    }
    died
}

/// `Side::lent_in_hand`.
pub(super) fn lent_in_hand(side: &Side, waiting: &Unit) -> (i32, i32) {
    let mut kit = Kit::new(side, None);
    let mut u = Unit { aura_attack: 0, aura_health: 0, ..*waiting };
    u.counts_as = kit.types(u.tribes);
    kit.size += 1;
    kit.evil += u.is(tribe::EVIL) as usize;
    kit.good += u.is(tribe::GOOD) as usize;
    u.lent_keywords = kit.held.iter().rev().fold(0, |all, h| all | kit.gives(h.id, &u, NOWHERE));
    let own = characters::own_bonus(&u, &kit);
    let mut lent = (own, own);
    for giver in side.units.iter().flatten() {
        let (reach, attack, health) = characters::aura(giver);
        if u.is(reach) {
            lent = (lent.0 + attack, lent.1 + health);
        }
    }
    for h in &kit.lenders {
        let (attack, health) =
            if h.hero { heroes::lends(h.id, &u, NOWHERE, &kit) } else { bonuses::lends(h.id, &u, NOWHERE, &kit) };
        lent = (lent.0 + h.times * attack, lent.1 + h.times * health);
    }
    u.received(lent.0, lent.1)
}

/// The place of a card that isn't on the board: neither row.
const NOWHERE: usize = SLOTS;

/// The slots a character in slot `from` supports.
pub(super) fn supported(from: usize, whole_front: bool) -> &'static [usize] {
    if whole_front && from >= 4 {
        &[0, 1, 2, 3]
    } else {
        super::IN_FRONT[from]
    }
}

/// How many times each support applies to a character. The extra times add up.
#[inline]
pub(super) fn supports_apply(to: &Unit, kit: &Kit) -> i32 {
    1 + kit.extra_supports + characters::extra_supports(to)
}

/// How many "you attack first" effects a side has: the one with more attacks first.
pub(super) fn attacks_first(side: &Side, kit: &Kit) -> i32 {
    let sandals: i32 = kit.held.iter().filter(|h| h.id == T_HERMES_SANDALS).map(|h| h.times).sum();
    let beans = side.spells.contains(&S_HERMES_MAGIC_BEANS);
    sandals + beans as i32 + kit.has(H_SAD_DRACULA) as i32
}

/// The steps at the start of a brawl, in order (docs/combat-trigger-order.md in the tracker; Ambrosia first is Hatball's ruling).
/// None: the card does nothing then.
pub fn start_step(id: CardId) -> Option<u8> {
    Some(match id {
        T_AMBROSIA => 0,
        T_IVORY_OWL => 1,
        C_HEARTWOOD_GUARDIAN => 2,
        C_LORDY => 3,
        C_KING_ARTHUR => 4,
        C_ASHWOOD_ELM => 5,
        C_ROBIN_WOOD | T_UGLY_GOSLING_HELM => RANDOM_STEP,
        T_THE_ROUND_TABLE => 7,
        S_POISON_APPLE => 8,
        T_JACKS_JUMPING_BEANS | T_MIRROR_MIRROR => ORDINARY_STEP,
        // (Blessing of Athena and Ride of the Valkyries act when you buy them. In a fight only other cards cast them.)
        S_EARTHQUAKE
        | S_FALLING_STARS
        | S_FIREBALL
        | S_LIGHTNING_BOLT
        | S_SHRIVEL
        | S_FOG
        | S_PIGOMORPH
        | S_SMITE
        | S_TOIL_AND_TROUBLE
        | T_DECK_OF_MANY_THINGS => 10,
        T_RING_OF_METEORS => 11,
        _ => return None,
    })
}

/// Does a spell cast in the shop do what it does in the brawl that follows? (The others are done by then.)
pub fn for_the_brawl(spell: CardId) -> bool {
    start_step(spell).is_some() || spell == S_KIDNAP || spell == S_HERMES_MAGIC_BEANS
}

/// The step of what has no place of its own in that order, but for the spells, which come right after it.
pub(super) const ORDINARY_STEP: u8 = 9;

/// The step whose effects play in a random order, whoever's they are.
pub(super) const RANDOM_STEP: u8 = 6;

/// When a treasure or hero reacts to deaths of one moment, in order: 0, 1 and
/// 2 come before everything else, 3 with the characters that watch deaths. After the Last Breaths: Mordred
/// (`hero_after_last_breaths`) and Time Flies.
pub(super) fn death_step(id: CardId) -> u8 {
    match id {
        T_PHOENIX_FEATHER | T_DRACULAS_SABER => 0,
        H_CHARON | T_MIRROR_MIRROR => 1,
        T_COIN_OF_CHARON | T_MONSTER_MANUAL => 2,
        _ => LAST_DEATH_STEP,
    }
}

pub(super) const LAST_DEATH_STEP: u8 = 3;
