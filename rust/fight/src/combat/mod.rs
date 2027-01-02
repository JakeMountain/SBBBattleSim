//! One fight between two boards.
//!
//! Its rules were checked against hundreds of real fights, step by step (the tracker's Fight Replay); the order things
//! happen in is written down, with its evidence, in the tracker's docs/combat-trigger-order.md (the TO- numbers in these
//! files). How to add a card: rust/README.md. How the code is laid out:
//!
//! - **This file says when things happen and in which order.** What a card does at a moment is a `match` arm in the file
//!   for its kind: `characters.rs`, `heroes.rs`, `spells.rs`, `treasures/`. `kit.rs` has the cards that change the rules
//!   themselves.
//! - `Unit` holds a character's *own* stats (`attack`, `health`, everything it has gained included) apart from what is
//!   lent to it (`aura_attack`, `aura_health`: supports, "your characters have ..."). `refresh_auras` works the lent part
//!   out from scratch whenever a board changes, so nothing has to be taken back by hand.
//! - Everything that changes own stats goes through `buff` / `buff_permanent`, everything that hurts through `damage`,
//!   `hurt` or `lose_health`.
//! - An attack out of turn (Court Wizard's, or one that Cupid causes) waits in `follow_ups` until the attack that set it
//!   off has played out.
//! - Deaths: characters that die at the same moment die together (`settle_deaths`): they all leave, then the attacker's
//!   slays play, then what reacts to deaths, then Last Breaths (the ones that summon first).

pub mod characters;
pub mod heroes;
pub mod kit;
pub mod spells;
pub mod treasures;
mod unit;

use crate::cards::{card, keyword, tribe, CardId, Kind, *};
use crate::referee::{Actor, Event, Referee, Word};
use crate::rng::Rng;
use arrayvec::ArrayVec;
pub use characters::quest_length;
use characters::{last_breath_rank, rule};
pub use kit::{for_the_brawl, NO_HERO};
use kit::{Held, Kit, LAST_DEATH_STEP, RANDOM_STEP};
use unit::{mark, FROM_INSIDE};
pub use unit::{Unit, SUMMONED};

/// Is the card's part in fights here? True for a card that has
/// no part in fights.
pub fn done(id: CardId) -> bool {
    match card(id).kind {
        Kind::Character => characters::DONE.contains(&id) || characters::TOKENS.contains(&id),
        Kind::Spell => spells::DONE.contains(&id) || spells::SHOP_ONLY.contains(&id),
        Kind::Treasure => {
            kit::DONE.contains(&id)
                || treasures::bonuses::DONE.contains(&id)
                || treasures::events::DONE.contains(&id)
                || treasures::SHOP_ONLY.contains(&id)
        }
        Kind::Hero => kit::DONE.contains(&id) || heroes::DONE.contains(&id) || heroes::SHOP_ONLY.contains(&id),
    }
}

/// Has the card a part in fights? (One that isn't done yet has.)
pub fn acts(id: CardId) -> bool {
    !(spells::SHOP_ONLY.contains(&id) || treasures::SHOP_ONLY.contains(&id) || heroes::SHOP_ONLY.contains(&id))
}

pub const SLOTS: usize = 7;
/// Places in the hand, in the game. (A `Side` can be given more.)
pub const HAND: usize = 4;
const MAX_TURNS: u32 = 100;

/// Slots 0-3 are the front row, 4-6 the back row (slots 1-7 in boards and for players).
const BEHIND: [&[usize]; SLOTS] = [&[4], &[4, 5], &[5, 6], &[6], &[], &[], &[]];
const IN_FRONT: [&[usize]; SLOTS] = [&[], &[], &[], &[], &[0, 1], &[1, 2], &[2, 3]];
/// Where a summon goes, by the slot it is summoned from: the first free one.
const SPAWN_ORDER: [[usize; SLOTS]; SLOTS] = [
    [0, 1, 2, 3, 4, 5, 6],
    [1, 2, 3, 0, 4, 5, 6],
    [2, 3, 1, 0, 4, 5, 6],
    [3, 2, 1, 0, 4, 5, 6],
    [4, 5, 6, 1, 0, 2, 3],
    [5, 6, 4, 2, 1, 0, 3],
    [6, 5, 4, 3, 2, 0, 1],
];

fn adjacent(a: usize, b: usize) -> bool {
    a.abs_diff(b) == 1 && (a < 4) == (b < 4)
}

/// Rules the game has since changed, for replaying fights from before the change (`Side::old_rules`): bits, and the names
/// that `board` reads. Only the game changing goes here: what the simulator had wrong is fixed, not kept.
pub mod old_rule {
    /// Shrivel's -12 Health was damage taken, so maximum Health stayed.
    pub const SHRIVEL_IS_DAMAGE: u8 = 1;
    /// Romeo's Juliet came back with what her board had lent her, too (TO-045).
    pub const JULIET_KEEPS_LENT: u8 = 1 << 1;
    pub const NAMES: [(&str, u8); 2] =
        [("shrivel-is-damage", SHRIVEL_IS_DAMAGE), ("juliet-keeps-lent", JULIET_KEEPS_LENT)];
}

/// One player's side as a fight starts.
#[derive(Clone, Debug)]
pub struct Side {
    pub units: [Option<Unit>; SLOTS],
    pub hero: CardId,
    pub level: u8,
    /// The hero's Health (Gingerbread Knight).
    pub health: i32,
    pub treasures: ArrayVec<CardId, 3>,
    /// What each new character of a tribe arrives with, by tribe bit ("... everywhere").
    pub everywhere: [(i32, i32); tribe::COUNT],
    /// Spells cast this round that act in the brawl, in order. One that is cast twice is in it twice.
    pub spells: ArrayVec<CardId, 24>,
    /// Characters in the hand, with their own stats, in the order they came there (Time Flies come out in it; `origin` is
    /// their place in the hand, which Mordred goes by). Only given if one can come out: with a Time Flies or Mordred. (This
    /// and `inside` are `Vec`s because an empty one costs nothing to copy.)
    pub hand: Vec<Unit>,
    /// Characters that another one holds: see `Unit::holds`.
    pub inside: Vec<Unit>,
    /// Counted over the whole game: spells cast (Scion of the Storm), Royals upgraded (Mihri).
    pub spells_cast: u16,
    pub royals_upgraded: u16,
    /// For tests: what happens at the start of the brawl on top, with the ordinary effects of that moment.
    pub staged: Vec<Staged>,
    /// Bits of `old_rule`: what this side still plays by. 0: the game as it is now.
    pub old_rules: u8,
}

/// Something that a test makes happen at the start of a brawl. (The stats of a starting board are as the game shows them,
/// so what a character lends, or does when it arrives, only shows in one that arrives or leaves later.)
#[derive(Clone, Debug, PartialEq)]
pub enum Staged {
    /// These characters are summoned around a slot.
    Summon(u8, Vec<Unit>),
    /// The character in this slot dies.
    Die(u8),
    Cast(CardId),
}

impl Default for Side {
    fn default() -> Self {
        Side {
            units: [None; SLOTS],
            hero: NO_HERO,
            level: 2,
            health: 40,
            treasures: ArrayVec::new(),
            everywhere: [(0, 0); tribe::COUNT],
            spells: ArrayVec::new(),
            hand: Vec::new(),
            inside: Vec::new(),
            spells_cast: 0,
            royals_upgraded: 0,
            staged: Vec::new(),
            old_rules: 0,
        }
    }
}

impl Side {
    /// Puts the lent stats on every character, for a board whose units hold their own stats only. What the other side of
    /// a fight lends (Eye of Ares) is not in them.
    pub fn refresh_auras(&mut self) {
        let kit = Kit::new(self, None);
        kit::refresh_auras(&mut self.units, &kit);
    }

    /// Turns two boards whose units hold the stats and types the game *shows* in a fight (as logs do)
    /// into own stats and types.
    pub fn from_shown(mut sides: [Side; 2]) -> [Side; 2] {
        let kits = [Kit::new(&sides[0], Some(&sides[1])), Kit::new(&sides[1], Some(&sides[0]))];
        for (side, kit) in sides.iter_mut().zip(kits) {
            side.take_off_lent(&kit);
        }
        sides
    }

    /// `from_shown` for a side in the shop, with nobody on the other side.
    pub fn without_lent(mut self) -> Side {
        let kit = Kit::new(&self, None);
        self.take_off_lent(&kit);
        self
    }

    fn take_off_lent(&mut self, kit: &Kit) {
        kit::refresh_auras(&mut self.units, kit);
        for u in self.units.iter_mut().flatten() {
            u.attack -= u.aura_attack;
            u.health -= u.aura_health;
            u.tribes = kit.own_types(u);
        }
    }

    /// What this side lends `card` while it waits in the hand, as the shop shows it: what it would have if it joined the
    /// board, but standing nowhere (so nothing that is for a place). It counts as one more character for what counts
    /// them (TO-043). What the other side lends (Eye of Ares) begins with the fight.
    pub fn lent_in_hand(&self, card: &Unit) -> (i32, i32) {
        kit::lent_in_hand(self, card)
    }

    /// The other way round: the units of two boards as the game shows them when they meet.
    pub fn as_shown(sides: [&Side; 2]) -> [[Option<Unit>; SLOTS]; 2] {
        [0, 1].map(|s| {
            let mut units = sides[s].units;
            kit::refresh_auras(&mut units, &Kit::new(sides[s], Some(sides[1 - s])));
            for u in units.iter_mut().flatten() {
                u.attack += u.aura_attack;
                u.health += u.aura_health;
                u.tribes = u.counts_as;
            }
            units
        })
    }
}

/// What a fight leaves behind for a player's next shop phase.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Spoils {
    /// Permanent stats gained, by the slot the character started in.
    pub gained: [(i32, i32); SLOTS],
    /// Quest progress, by starting slot.
    pub quest: [u16; SLOTS],
    pub survived: [bool; SLOTS],
    /// Its player loses the card for good: Humpty Dumpty, who died as himself.
    pub gone: [bool; SLOTS],
    pub gold: i32,
    pub everywhere: [(i32, i32); tribe::COUNT],
    /// Feasting Dragon: what characters in the shop gain from now on.
    pub shop_bonus: i32,
    /// Lucky: how much cheaper random characters of the next shop get (one entry a character).
    pub discounts: ArrayVec<u8, 8>,
    /// Ogre Princess: random characters for the hand; true = of the player's own level.
    pub gifts: ArrayVec<bool, 8>,
    /// Characters for the hand, as they are (Kidnap, Gloves of Thieving).
    pub cards: Vec<Unit>,
    /// Characters that are another one from now on, by the slot they started in (Polywoggle).
    pub becomes: Vec<(u8, Unit)>,
    /// Characters of the other side that died (Zippee).
    pub kills: u16,
    /// Spells its cards cast in the brawl.
    pub spells_cast: u16,
    /// Aon's Slays: what spells cost less next round.
    pub spell_discount: u8,
}

#[derive(Clone, Debug)]
pub struct Outcome {
    /// 0 or 1: the seat that won. None: a draw.
    pub winner: Option<usize>,
    pub damage: i32,
    pub spoils: [Spoils; 2],
}

struct Fight<'a, R: Referee> {
    sides: [Side; 2],
    kits: [Kit; 2],
    spoils: [Spoils; 2],
    /// The slot each side attacks from next, and whether it has attacked at all.
    turn: [(usize, bool); 2],
    /// The types of the characters each side started with, by slot.
    started: [[u16; SLOTS]; 2],
    /// Has a character died of a bonus that ended, and has that death still to play?
    death_due: bool,
    /// The strongest Juliet of each side that died and stayed dead (Romeo).
    fallen_juliet: [Option<Unit>; 2],
    /// Which rules that a character changes (`characters::rule`) may be changed on each side: bits of all who have been
    /// there. A side without such a character pays for one look at this.
    changed: [u8; 2],
    /// Attacks out of turn that are still to come, the next one last.
    follow_ups: ArrayVec<FollowUp, 32>,
    /// The last `Unit::ticket` given out.
    tickets: u8,
    /// Each side's dead Evil characters, in the order they died (The Great Pumpkin).
    graveyard: [ArrayVec<Grave, GRAVES>; 2],
    /// Trojan Donkeys, as (side, slot), that survived damage with no room: they wait for the deaths of that moment.
    donkeys: ArrayVec<(u8, u8), 8>,
    /// What characters of either side hold, side 0's list before side 1's: `Unit::holds` leads into this during the fight.
    inside: Vec<Unit>,
    /// The card whose blow is landing, for a referee that listens.
    striker: Option<CardId>,
    referee: &'a mut R,
}

/// An attack out of turn: by the character of side `side` with this ticket, on one of side `enemy`.
#[derive(Clone, Copy)]
struct FollowUp {
    side: u8,
    enemy: u8,
    /// Where it stood when this was noted. A Phoenix Feather may have moved it since.
    slot: u8,
    ticket: u8,
}

/// A character that died: it is off the board, with the stats and types it died with. (Also a living one whose Last
/// Breath something else sets off: Trophy Hunter, Copycat.)
#[derive(Clone, Copy, Debug)]
struct Dead {
    side: usize,
    slot: usize,
    unit: Unit,
    /// Where it stands now, if something brought it back (Phoenix Feather) or it never died.
    back: Option<usize>,
}

type AllDead = ArrayVec<Dead, 14>;

/// Where a dead character was, and its level.
#[derive(Clone, Copy)]
struct Grave {
    slot: u8,
    level: u8,
}

/// More dead Evil characters of one side than this aren't remembered.
const GRAVES: usize = 32;

/// Something that acts at the start of the brawl.
#[derive(Clone, Copy)]
struct Starter {
    step: u8,
    side: usize,
    who: Who,
}

impl Starter {
    fn actor(&self) -> Actor {
        let (slot, card, word) = match self.who {
            Who::Character(slot, id) => (Some(slot), id, Word::Other),
            Who::Treasure(h) => (None, h.id, Word::Other),
            Who::Spell(id) => (None, id, Word::Spell),
            Who::Staged(_) => (None, NO_HERO, Word::Other),
        };
        Actor { side: self.side, slot, card, word }
    }
}

#[derive(Clone, Copy)]
enum Who {
    Character(usize, CardId),
    Treasure(Held),
    Spell(CardId),
    /// One of `Side::staged`.
    Staged(usize),
}

/// An attack that is over but for its deaths: who attacked, and the slots of what it killed.
struct Attack {
    side: usize,
    slot: usize,
    enemy: usize,
    killed: ArrayVec<usize, 3>,
}

fn wombats(u: &Unit) -> bool {
    u.card == C_WOMBATS_IN_DISGUISE
}

/// Fights `a` against `b`, both holding own stats (see `Side::from_shown`).
pub fn fight(a: &Side, b: &Side, rng: &mut Rng) -> Outcome {
    fight_with(a, b, rng, MAX_TURNS).0
}

/// `fight`, where `referee` makes the random choices and may listen to what happens, and which stops after `turns`
/// turns (then nobody has won). Also gives the two sides as they stand at the end.
pub fn fight_with<R: Referee>(a: &Side, b: &Side, referee: &mut R, turns: u32) -> (Outcome, [Side; 2]) {
    let mut f = Fight {
        kits: [Kit::new(a, Some(b)), Kit::new(b, Some(a))],
        sides: [a.clone(), b.clone()],
        spoils: Default::default(),
        turn: [(0, false); 2],
        started: [[0; SLOTS]; 2],
        death_due: false,
        fallen_juliet: [None; 2],
        changed: [0; 2],
        follow_ups: ArrayVec::new(),
        tickets: 0,
        graveyard: Default::default(),
        donkeys: ArrayVec::new(),
        inside: Vec::new(),
        striker: None,
        referee,
    };
    let first_list = a.inside.len() as u8;
    if !a.inside.is_empty() || !b.inside.is_empty() {
        f.one_list(first_list);
    }
    for s in 0..2 {
        for (slot, u) in f.sides[s].units.iter_mut().enumerate() {
            if let Some(u) = u {
                u.origin = slot as u8;
                u.damage = 0;
                f.spoils[s].quest[slot] = u.quest;
            }
        }
        f.refresh(s);
        f.started[s] = f.sides[s].units.map(|u| u.map_or(0, |u| u.counts_as));
        // (only now: what a side is lent as the fight starts is no gain)
        f.changed[s] = f.sides[s].units.iter().flatten().fold(0, |all, u| all | characters::changes(u.card));
    }
    let eager = [0, 1].map(|s| kit::attacks_first(&f.sides[s], &f.kits[s]));
    let first = match eager[0].cmp(&eager[1]) {
        std::cmp::Ordering::Greater => 0,
        std::cmp::Ordering::Less => 1,
        std::cmp::Ordering::Equal => f.referee.first(),
    };
    f.start_of_brawl(first);
    let winner = f.play(first, turns.min(MAX_TURNS));
    let damage = winner.map_or(0, |w| {
        f.sides[w].level as i32 + f.sides[w].units.iter().flatten().map(|u| if u.golden { 3 } else { 1 }).sum::<i32>()
    });
    for s in 0..2 {
        let more = if winner == Some(s) { treasures::bonuses::for_a_win(&f.kits[s]) } else { 0 };
        for u in f.sides[s].units.iter().flatten().filter(|u| u.started()) {
            f.spoils[s].survived[u.origin as usize] = true;
            f.spoils[s].gold += characters::gold_for_surviving(u);
            let kept = &mut f.spoils[s].gained[u.origin as usize];
            (kept.0, kept.1) = (kept.0 + more, kept.1 + more);
        }
    }
    if !f.inside.is_empty() {
        f.two_lists(first_list as usize);
    }
    (Outcome { winner, damage, spoils: f.spoils }, f.sides)
}

/// What the cards' files use.
impl<R: Referee> Fight<'_, R> {
    /// Tells the referee that something happened. (All of these are nothing at all for one that doesn't listen.)
    #[inline(always)]
    fn saw(&mut self, event: Event) {
        if R::LISTENS {
            self.referee.saw(&self.sides, event);
        }
    }

    /// A card starts doing something, until the `done` that goes with it. Whatever a card does belongs between the two: it
    /// is how a referee knows whose random choice it is asked for.
    #[inline(always)]
    fn acts(&mut self, side: usize, slot: Option<usize>, card: CardId, word: Word) {
        self.saw(Event::Acts(Actor { side, slot, card, word }));
    }

    #[inline(always)]
    fn done(&mut self) {
        self.saw(Event::ActsNoMore);
    }

    /// The living character in a slot.
    fn unit(&mut self, side: usize, slot: usize) -> Option<&mut Unit> {
        self.sides[side].units[slot].as_mut().filter(|u| !u.dead)
    }

    /// The slots of a side's living characters that `keep` accepts.
    fn slots(&self, side: usize, keep: impl Fn(usize, &Unit) -> bool) -> ArrayVec<usize, SLOTS> {
        (0..SLOTS).filter(|&i| self.sides[side].units[i].as_ref().is_some_and(|u| !u.dead && keep(i, u))).collect()
    }

    /// The slot of one of a side's living characters that `keep` accepts, at random.
    fn random(&mut self, side: usize, keep: impl Fn(usize, &Unit) -> bool) -> Option<usize> {
        let slots = self.slots(side, keep);
        (!slots.is_empty()).then(|| self.referee.character(&self.sides, side, &slots))
    }

    /// Is there room for one more character?
    fn has_room(&self, side: usize) -> bool {
        self.sides[side].units.iter().any(|u| u.is_none())
    }

    /// Stats for the rest of the brawl.
    fn buff(&mut self, side: usize, slot: usize, attack: i32, health: i32) {
        if let Some(u) = self.unit(side, slot) {
            u.gain_this_brawl(attack, health);
            u.dead = u.current_health() <= 0;
            self.gained(side, slot, attack, health);
            self.check_lancelot(side, slot);
        }
    }

    /// Stats the character keeps after the brawl.
    fn buff_permanent(&mut self, side: usize, slot: usize, attack: i32, health: i32) {
        if let Some(u) = self.unit(side, slot) {
            u.gain(attack, health);
            u.dead = u.current_health() <= 0;
            let origin = u.origin;
            self.keep(side, origin, attack, health);
            self.gained(side, slot, attack, health);
            self.check_lancelot(side, slot);
        }
    }

    /// A bonus of this much was given to a side's character. Everything that gives stats in a fight comes past here, `give`
    /// or `refresh`, for who shares them (Echowood).
    #[inline]
    fn gained(&mut self, side: usize, slot: usize, attack: i32, health: i32) {
        if self.changed[side] & rule::GAINS != 0 {
            let stats = self.sides[side].units[slot].map_or((0, 0), |u| u.received(attack, health));
            self.share_gain(side, Some(slot), stats);
        }
    }

    /// What a summoner gives `unit`, which it is about to summon ("... and give it my Attack and Health"): a bonus like
    /// any other, on top of the stats of its own that it arrives with.
    fn give(&mut self, side: usize, unit: &mut Unit, attack: i32, health: i32) {
        unit.gain(attack, health);
        if self.changed[side] & rule::GAINS != 0 && self.has_room(side) {
            self.share_gain(side, None, unit.received(attack, health));
        }
    }

    /// Notes stats for the character that started in slot `origin`: it has them in the next shop phase. (As given: there
    /// it doubles them again if it does that.)
    fn keep(&mut self, side: usize, origin: u8, attack: i32, health: i32) {
        if origin < FROM_INSIDE {
            let kept = &mut self.spoils[side].gained[origin as usize];
            kept.0 += attack;
            kept.1 += health;
        } else if origin != SUMMONED {
            let card = &mut self.inside[(origin - FROM_INSIDE) as usize];
            (card.attack, card.health) = (card.attack + attack, card.health + health);
        }
    }

    /// Permanent stats for a character that died: for the one that is back on the board, or else for the card its player
    /// still has.
    fn dead_gains(&mut self, dead: &mut Dead, attack: i32, health: i32) {
        match dead.back {
            Some(at) => self.buff_permanent(dead.side, at, attack, health),
            None => {
                dead.unit.gain(attack, health);
                self.keep(dead.side, dead.unit.origin, attack, health);
            }
        }
    }

    /// "Give all your <tribe> everywhere ...", for all but the living on the board: what arrives later, and the
    /// characters that already died this fight (hypothesis: they are still yours, so they come back with it).
    fn grow_everywhere(&mut self, side: usize, tribes: u16, attack: i32, health: i32) {
        let bit = tribes.trailing_zeros() as usize;
        for origin in 0..SLOTS {
            let alive = !self.slots(side, |_, u| u.origin as usize == origin).is_empty();
            if self.started[side][origin] & tribes != 0 && !alive {
                self.keep(side, origin as u8, attack, health);
            }
        }
        for table in [&mut self.sides[side].everywhere, &mut self.spoils[side].everywhere] {
            table[bit].0 += attack;
            table[bit].1 += health;
        }
    }

    fn progress_quest(&mut self, side: usize, slot: usize, amount: i32) {
        if let Some(u) = &mut self.sides[side].units[slot] {
            u.quest = u.quest.saturating_sub(amount as u16);
            if u.started() {
                self.spoils[side].quest[u.origin as usize] = u.quest;
            }
        }
    }

    /// One more for the quest of a character that slew, which may have died itself.
    fn progress_slayers_quest(&mut self, side: usize, slayer: &mut Unit) {
        slayer.quest -= 1;
        if slayer.started() {
            self.spoils[side].quest[slayer.origin as usize] = slayer.quest;
        }
    }

    /// "Once a brawl": true the first time this card of this side asks.
    fn once(&mut self, side: usize, id: CardId) -> bool {
        let tally = self.tally(side, id);
        *tally += 1;
        *tally == 1
    }

    /// The number that a card of this side keeps during the brawl, 0 at first.
    fn tally(&mut self, side: usize, id: CardId) -> &mut i32 {
        let all = &mut self.kits[side].tallies;
        let at = all.iter().position(|t| t.0 == id).unwrap_or(all.len());
        if at == all.len() {
            all.push((id, 0));
        }
        &mut all[at].1
    }

    /// The strongest (or weakest) character: by Attack, then by cost, then at random.
    fn extreme(&mut self, side: usize, strongest: bool) -> Option<usize> {
        let key = |u: &Unit| (u.shown_attack(), u.cost);
        let keys = self.sides[side].units.iter().flatten().filter(|u| !u.dead).map(key);
        let best = if strongest { keys.max() } else { keys.min() }?;
        self.random(side, |_, u| key(u) == best)
    }

    /// Hurts one character. The caller plays the deaths (`settle_deaths`) once everything of that moment is done; `hurt`
    /// does both. Damage that is prevented (Soltak Ancient) counts as survived.
    fn damage(&mut self, side: usize, slot: usize, amount: i32) {
        if amount > 0 && self.protected(side, slot) {
            self.after_survived_damage(side, slot);
        } else {
            self.damage_unprotected(side, slot, amount);
        }
    }

    /// Is all damage to this slot prevented, but for what an attacker gets back?
    #[inline]
    fn protected(&self, side: usize, slot: usize) -> bool {
        self.changed[side] & rule::DAMAGE != 0 && self.behind_a_soltak(side, slot)
    }

    /// `damage` that nothing prevents: what an attacker gets back.
    fn damage_unprotected(&mut self, side: usize, slot: usize, amount: i32) {
        if amount <= 0 {
            return;
        }
        let Some(u) = self.unit(side, slot) else { return };
        u.damage += amount;
        u.dead = u.current_health() <= 0;
        let survived = !u.dead;
        self.saw(Event::Damage { side, slot, amount, by: self.striker });
        if survived {
            let striker = self.striker.take();
            self.after_survived_damage(side, slot);
            self.striker = striker;
        }
    }

    /// Damage to several characters at once, and everything their deaths set off.
    fn hurt(&mut self, side: usize, slots: &[usize], amount: i32) {
        for &slot in slots {
            self.damage(side, slot, amount);
        }
        self.settle_deaths(None);
    }

    /// Health that goes without being damage, so nothing that answers damage sees it (Shrivel, by its old rule).
    fn lose_health(&mut self, side: usize, slot: usize, amount: i32) {
        if let Some(u) = self.unit(side, slot) {
            u.damage += amount;
            u.dead = u.current_health() <= 0;
            self.settle_deaths(None);
        }
    }

    /// "Reduce Health to 1." `this_brawl` (Poison Apple): the end of a bonus it has now takes nothing away from the 1.
    /// Otherwise (Rotten Appletree) it does, and the character can die of it. Either way what it loses is for this brawl: a
    /// copy that a player keeps (Kidnap) has it back.
    fn health_to_one(&mut self, side: usize, slot: usize, this_brawl: bool) {
        if let Some(u) = self.unit(side, slot) {
            u.damage = 0;
            let before = u.health;
            if this_brawl {
                u.absorbed += u.aura_health;
                u.aura_health = 0;
            }
            u.health = 1 - u.aura_health;
            u.brawl.1 = u.brawl.1.saturating_add((u.health - before) as i16);
        }
    }

    /// Turns a character into another card, in its slot.
    fn transform(&mut self, side: usize, slot: usize, into: Unit) {
        if let Some(u) = self.unit(side, slot) {
            let was = u.card;
            let new = Unit { has_attacked: u.has_attacked, marks: u.marks, ..into };
            if self.changed[side] & rule::GAINS != 0 {
                // (first what the old one lent ends, then the new one arrives: what is lent now is a gain, all of it)
                self.sides[side].units[slot] = None;
                self.refresh(side);
            }
            self.sides[side].units[slot] = Some(new);
            self.changed[side] |= characters::changes(new.card);
            self.refresh(side);
            self.saw(Event::Transform { side, slot, was });
        }
    }

    /// Summons new characters one at a time around `slot`, while there is room. They come with what their player's
    /// characters of that type have "everywhere".
    fn summon(&mut self, side: usize, slot: usize, units: &[Unit]) {
        let mut arrivals: ArrayVec<Unit, SLOTS> = units.iter().take(SLOTS).copied().collect();
        for u in &mut arrivals {
            u.origin = SUMMONED;
            u.counts_as = self.kits[side].types(u.tribes);
            for (bit, &(attack, health)) in self.sides[side].everywhere.iter().enumerate() {
                if u.counts_as & (1 << bit) != 0 {
                    u.gain(attack, health);
                }
            }
        }
        self.summon_as_is(side, slot, &arrivals, false, false);
    }

    /// Summons characters that exist already, as they are: copies, one from the hand, or (`returned`) one that comes back
    /// from the dead, whose own "when I'm summoned" doesn't play. `as_it_died`: it has the stats it died with, what was
    /// lent to it then included, not what its slot lends it now. Gives the slots they got.
    fn summon_as_is(
        &mut self,
        side: usize,
        slot: usize,
        units: &[Unit],
        returned: bool,
        as_it_died: bool,
    ) -> ArrayVec<usize, SLOTS> {
        let mut arrived: ArrayVec<usize, SLOTS> = ArrayVec::new();
        for unit in units {
            let Some(at) = SPAWN_ORDER[slot].into_iter().find(|&i| self.sides[side].units[i].is_none()) else { break };
            let changes = characters::changes(unit.card);
            if changes & rule::GAINS & !self.changed[side] != 0 {
                self.refresh(side); // (what those before it are lent is no gain that it sees)
            }
            self.sides[side].units[at] = Some(*unit);
            self.changed[side] |= changes;
            if self.changed[side] & rule::GAINS != 0 {
                // (each arrives by itself, and gains all it is lent, also if it comes back with what it was lent before)
                self.sides[side].units[at] = Some(Unit { aura_attack: 0, aura_health: 0, ..*unit });
                self.refresh(side);
            }
            arrived.push(at);
        }
        self.refresh(side);
        if arrived.is_empty() {
            return arrived;
        }
        for &slot in &arrived {
            self.saw(Event::Summon { side, slot });
        }
        if as_it_died {
            for (&at, before) in arrived.iter().zip(units) {
                let u = self.sides[side].units[at].as_mut().unwrap();
                u.attack += before.aura_attack - u.aura_attack;
                u.health += before.aura_health - u.aura_health;
            }
        }
        if let Some(hero) = self.kits[side].hero() {
            self.acts(side, None, hero.id, Word::Other);
            self.hero_summoned(hero, side, &arrived);
            self.done();
        }
        self.on_summon(side, &arrived);
        for h in self.kits[side].treasures() {
            self.acts(side, None, h.id, Word::Other);
            self.treasure_summoned(h, side, &arrived);
            self.done();
        }
        self.on_summon_last(side, &arrived, returned);
        arrived
    }

    /// For an existing character that arrived on a board again (Southern Siren's copy, a Phoenix Feather's return), with
    /// what that board lends it: if that leaves it no Health (Shrivel lowers the maximum), it is a 1 Health character, as
    /// the game shows it.
    fn stand_with_one_health(&mut self, side: usize, arrived: &[usize]) {
        for &at in arrived {
            if let Some(u) = self.unit(side, at) {
                u.health += (1 - u.current_health()).max(0);
            }
        }
    }

    /// Summons the character at `index` of the hand. False: there is no room.
    fn summon_from_hand(&mut self, side: usize, slot: usize, index: usize) -> bool {
        if !self.has_room(side) {
            return false;
        }
        let u = self.sides[side].hand.remove(index);
        self.summon_as_is(side, slot, &[Unit { origin: SUMMONED, ..u.exact_copy() }], false, false);
        true
    }

    /// "Cast a random spell" (Monster Book, the 9th Book of Merlin; at the start of the brawl Deck of Many Things).
    fn cast_random_spell(&mut self, side: usize, at_the_start: bool) {
        if let Some(spell) = spells::random_spell(self.sides[side].level, at_the_start, self.referee) {
            self.cast_spell(side, spell);
        }
    }

    /// Casts a spell for this side during the brawl (Deck of Many Things, Monster Book): whoever reacts to its player
    /// casting a spell sees it, and then it does what it does. (The spells you start the brawl with were seen when you
    /// cast them in the shop.)
    fn cast_spell(&mut self, side: usize, spell: CardId) {
        self.kits[side].spells_cast += 1;
        self.spoils[side].spells_cast += 1;
        self.refresh(side);
        if let Some(hero) = self.kits[side].hero() {
            self.acts(side, None, hero.id, Word::Other);
            self.hero_you_cast(hero, side, spell);
            self.done();
        }
        self.you_cast(side, spell);
        self.cast(side, spell);
    }

    /// Works out again what is lent to a side's characters. Only needed after a change that the functions above don't
    /// make.
    #[inline]
    fn refresh(&mut self, side: usize) {
        if self.changed[side] & rule::GAINS != 0 {
            self.refresh_and_share(side);
        } else {
            self.death_due |= kit::refresh_auras(&mut self.sides[side].units, &self.kits[side]);
        }
    }

    /// `refresh`, where what a character is lent from now on is a gain that others share.
    #[cold]
    fn refresh_and_share(&mut self, side: usize) {
        let lent = |u: &Option<Unit>| u.filter(|u| !u.dead).map_or((0, 0), |u| (u.aura_attack, u.aura_health));
        let before = self.sides[side].units.each_ref().map(lent);
        self.death_due |= kit::refresh_auras(&mut self.sides[side].units, &self.kits[side]);
        let now = self.sides[side].units.each_ref().map(lent);
        for slot in 0..SLOTS {
            self.share_gain(side, Some(slot), (now[slot].0 - before[slot].0, now[slot].1 - before[slot].1));
        }
    }

    /// Stats for the slayer itself, on the board or already dead.
    fn slayer_gains(&mut self, side: usize, slot: usize, attacker: &mut Unit, stats: (i32, i32), permanent: bool) {
        let (attack, health) = stats;
        match (attacker.dead, permanent) {
            (false, true) => self.buff_permanent(side, slot, attack, health),
            (false, false) => self.buff(side, slot, attack, health),
            (true, true) => {
                attacker.gain(attack, health);
                self.keep(side, attacker.origin, attack, health);
            }
            (true, false) => attacker.gain_this_brawl(attack, health),
        }
    }
}

/// Who is inside whom.
impl<R: Referee> Fight<'_, R> {
    /// Puts what both sides hold into one list: a copy of a Captain Croc on the other side leads to the same cards.
    #[cold]
    fn one_list(&mut self, first: u8) {
        let Side { units, hand, inside, .. } = &mut self.sides[1];
        for u in units.iter_mut().flatten().chain(hand).chain(&mut *inside).filter(|u| u.holds != 0) {
            u.holds += first;
        }
        self.inside = self.sides.iter_mut().flat_map(|s| std::mem::take(&mut s.inside)).collect();
    }

    /// Gives each side its own list back, with what the cards in it gained for good. (A copy of the other side's Croc
    /// holds nothing that its side has: 0.)
    #[cold]
    fn two_lists(&mut self, first: usize) {
        let second = self.inside.split_off(first);
        self.sides[0].inside = std::mem::take(&mut self.inside);
        self.sides[1].inside = second;
        for (side, spoils) in self.spoils.iter_mut().enumerate() {
            let Side { units, hand, inside, .. } = &mut self.sides[side];
            let kept = spoils.becomes.iter_mut().map(|b| &mut b.1);
            for u in units.iter_mut().flatten().chain(hand).chain(&mut *inside).chain(kept).filter(|u| u.holds != 0) {
                let own = if side == 0 { u.holds as usize <= first } else { u.holds as usize > first };
                u.holds = if own { u.holds - (side * first) as u8 } else { 0 };
            }
        }
    }
}

/// What acts at the start of the brawl, in order. (Room for both boards, their treasures and spells, and what tests stage.)
type Queue = ArrayVec<Starter, 48>;

/// The course of a fight.
impl<R: Referee> Fight<'_, R> {
    // ---- the start --------------------------------------------------------------------------------------------------

    /// Everything that acts at the start of the brawl, by `kit::start_step`, then the bonus attacks.
    fn start_of_brawl(&mut self, first: usize) {
        let mut queue: Queue = ArrayVec::new();
        let add = |queue: &mut Queue, card: CardId, side: usize, who: Who| {
            if let Some(step) = kit::start_step(card) {
                let at = queue.iter().rposition(|s| s.step <= step).map_or(0, |i| i + 1);
                queue.insert(at, Starter { step, side, who });
            }
        };
        for (side, s) in self.sides.iter().enumerate() {
            for (slot, u) in s.units.iter().enumerate() {
                if let Some(u) = u {
                    add(&mut queue, u.card, side, Who::Character(slot, u.card));
                }
            }
        }
        for (side, kit) in self.kits.iter().enumerate() {
            for h in kit.treasures().filter(|h| h.id != T_DECK_OF_MANY_THINGS) {
                add(&mut queue, h.id, side, Who::Treasure(h));
            }
        }
        #[allow(clippy::needless_range_loop)] // (the loop changes `self`)
        for side in 0..2 {
            for i in 0..self.sides[side].staged.len() {
                queue.push(Starter { step: kit::ORDINARY_STEP, side, who: Who::Staged(i) });
            }
        }
        // The first attacker's spells, held and then the Deck's, before the other player's (TO-049).
        for side in [first, 1 - first] {
            for &spell in &self.sides[side].spells {
                add(&mut queue, spell, side, Who::Spell(spell));
            }
            for h in self.kits[side].treasures().filter(|h| h.id == T_DECK_OF_MANY_THINGS) {
                add(&mut queue, h.id, side, Who::Treasure(h));
            }
        }
        let from = queue.iter().position(|s| s.step >= RANDOM_STEP).unwrap_or(queue.len());
        let to = queue.iter().position(|s| s.step > RANDOM_STEP).unwrap_or(queue.len());
        self.referee.order(&mut queue[from..to], Starter::actor);
        for s in &queue[..to] {
            self.start(*s);
        }
        for side in 0..2 {
            for slot in 0..SLOTS {
                self.check_lancelot(side, slot);
            }
        }
        for s in &queue[to..] {
            self.start(*s);
        }
        for side in [first, 1 - first] {
            for slot in self.slots(side, |_, u| u.card == C_LIGHTNING_DRAGON) {
                if self.unit(side, slot).is_some_and(|u| u.card == C_LIGHTNING_DRAGON) {
                    self.acts(side, Some(slot), C_LIGHTNING_DRAGON, Word::Other);
                    self.attack(side, slot, 1 - side);
                    self.done();
                }
            }
        }
    }

    fn start(&mut self, s: Starter) {
        self.saw(Event::Acts(s.actor()));
        self.start_acting(s);
        self.done();
    }

    fn start_acting(&mut self, s: Starter) {
        match s.who {
            Who::Character(slot, id) => {
                if self.unit(s.side, slot).is_some_and(|u| u.card == id) {
                    self.start_effect(s.side, slot);
                }
            }
            Who::Treasure(h) => self.treasure_start(h, s.side),
            Who::Spell(id) => self.cast(s.side, id),
            Who::Staged(i) => match self.sides[s.side].staged[i].clone() {
                Staged::Summon(slot, units) => self.summon(s.side, slot as usize, &units),
                Staged::Cast(spell) => self.cast_spell(s.side, spell),
                Staged::Die(slot) => {
                    if let Some(u) = &mut self.sides[s.side].units[slot as usize] {
                        u.dead = true;
                        self.death_due = true;
                        self.settle_deaths(None);
                    }
                }
            },
        }
    }

    // ---- attacks ----------------------------------------------------------------------------------------------------

    fn play(&mut self, first: usize, turns: u32) -> Option<usize> {
        let mut side = first;
        for _ in 0..turns {
            let alive = [0, 1].map(|s| self.sides[s].units.iter().any(|u| u.is_some()));
            match alive {
                [false, false] => return None,
                [true, false] => return Some(0),
                [false, true] => return Some(1),
                _ => {}
            }
            if !self.sides.iter().any(|s| s.units.iter().flatten().any(|u| u.shown_attack() > 0)) {
                return None;
            }
            if let Some(slot) = self.next_attacker(side) {
                self.attack(side, slot, 1 - side);
            }
            side = 1 - side;
        }
        None
    }

    /// The slot whose turn it is. The turn moves on only when the side's last attacker still stands in its slot: a
    /// character summoned into a dead attacker's slot goes next.
    fn next_attacker(&mut self, side: usize) -> Option<usize> {
        let (mut slot, started) = self.turn[side];
        let units = &mut self.sides[side].units;
        if started && units[slot].is_some_and(|u| u.has_attacked) {
            slot = (slot + 1) % SLOTS;
        }
        for u in units.iter_mut().flatten() {
            u.has_attacked = false;
        }
        for _ in 0..SLOTS {
            if let Some(u) = units[slot].as_mut().filter(|u| u.shown_attack() > 0) {
                u.has_attacked = true;
                self.turn[side] = (slot, true);
                return Some(slot);
            }
            slot = (slot + 1) % SLOTS;
        }
        self.turn[side] = (slot, true);
        None
    }

    /// The character in `slot` attacks one of side `enemy`, and then come the attacks out of turn that this sets off, each
    /// with those that it sets off itself before the next.
    fn attack(&mut self, side: usize, slot: usize, enemy: usize) {
        self.strike(side, slot, enemy);
        if !self.follow_ups.is_empty() {
            self.play_follow_ups();
        }
    }

    /// (By itself: within `attack` it made every fight 2% slower.)
    #[cold]
    #[inline(never)]
    fn play_follow_ups(&mut self) {
        while let Some(f) = self.follow_ups.pop() {
            // (first the slots nearest to where it was: a further copy that Phoenix Feather makes arrives after it)
            let mut near = SPAWN_ORDER[f.slot as usize].into_iter();
            let side = f.side as usize;
            if let Some(slot) = near.find(|&i| self.unit(side, i).is_some_and(|u| u.ticket == f.ticket)) {
                self.strike(side, slot, f.enemy as usize);
            }
        }
    }

    /// An attack out of turn, for the character in `slot`, once this attack and what was noted later have played out.
    fn follow_up(&mut self, side: usize, slot: usize, enemy: usize) {
        if let Some(ticket) = self.ticket(side, slot) {
            let _ =
                self.follow_ups.try_push(FollowUp { side: side as u8, enemy: enemy as u8, slot: slot as u8, ticket });
        }
    }

    fn ticket(&mut self, side: usize, slot: usize) -> Option<u8> {
        let u = self.sides[side].units[slot].as_mut()?;
        if u.ticket == 0 {
            self.tickets = self.tickets.wrapping_add(1).max(1);
            u.ticket = self.tickets;
        }
        Some(u.ticket)
    }

    /// One attack, with everything it sets off but further attacks: those are noted. `enemy` is the other side, or its
    /// own if a Cupid turned it: then it doesn't pick itself.
    fn strike(&mut self, side: usize, slot: usize, enemy: usize) {
        let Some(attacker) = self.unit(side, slot).copied() else { return };
        let other = |i: usize| i != slot || side != enemy;
        let front = self.slots(enemy, |i, _| i < 4 && other(i));
        let back = self.slots(enemy, |i, _| i >= 4 && other(i));
        let (wanted, rest) = if attacker.has(keyword::FLYING) { (back, front) } else { (front, back) };
        let of = if wanted.is_empty() { &rest } else { &wanted };
        if of.is_empty() {
            return;
        }
        let target = self.referee.target(&self.sides, enemy, of);

        // Before the blows: what the attacker's side does, then the one that is attacked, then Medusa.
        for h in self.kits[side].treasures() {
            self.acts(side, None, h.id, Word::Other);
            self.treasure_before_attack(h, side, slot);
            self.done();
        }
        self.before_attack(side, slot);
        self.when_attacked(enemy, target, side, slot);
        self.just_before_the_blow(side, slot, enemy, target);
        let Some(attacker) = self.unit(side, slot).copied() else { return };
        let Some(defender) = self.unit(enemy, target).copied() else { return };

        // (a Cupid's target attacks next, unless this kills it for good)
        let lures = attacker.card == C_CUPID && attacker.shown_attack() > 0 && !self.protected(enemy, target);
        let lured = if lures { self.ticket(enemy, target) } else { None };

        self.saw(Event::Attack { side, slot, enemy, target });
        // Both hits are for the Attack as they started.
        if !attacker.has(keyword::RANGED) {
            self.striker = Some(defender.card);
            self.damage_unprotected(side, slot, defender.shown_attack());
        }
        let mut hit: ArrayVec<usize, 3> = ArrayVec::new();
        hit.push(target);
        if attacker.card == C_DOOMBREATH {
            hit.extend(self.slots(enemy, |i, _| BEHIND[target].contains(&i) && other(i)));
        }
        let watched = self.changed[enemy] & rule::BONUS_ATTACKS != 0;
        if watched {
            for &t in &hit {
                self.sides[enemy].units[t].iter_mut().for_each(|u| u.marks |= mark::ATTACKED);
            }
        }
        self.striker = Some(attacker.card);
        let mut killed = ArrayVec::new();
        for &t in &hit {
            let quest = attacker.card == C_HERCULES && attacker.quest > 0 && !self.protected(enemy, t);
            let before = if quest { self.unit(enemy, t).map_or(0, |u| u.current_health()) } else { 0 };
            self.damage(enemy, t, attacker.shown_attack());
            if quest {
                self.progress_quest(side, slot, attacker.shown_attack().min(before.max(0)));
            }
            if self.sides[enemy].units[t].is_some_and(|u| u.dead) {
                killed.push(t);
            }
        }
        self.striker = None;
        let noted = self.follow_ups.len();
        self.settle_deaths(Some(Attack { side, slot, enemy, killed }));

        // What this one set off: the attack of a Cupid's target first, then the bonus attacks in their order.
        if watched {
            self.sides[enemy].units.iter_mut().flatten().for_each(|u| u.marks &= !mark::ATTACKED);
            self.follow_ups[noted..].reverse();
        }
        if let Some(ticket) = lured {
            let (side, slot) = (enemy as u8, target as u8);
            let _ = self.follow_ups.try_push(FollowUp { side, enemy: side, slot, ticket });
        }
    }

    // ---- deaths -----------------------------------------------------------------------------------------------------

    /// Plays every death that is due, as one moment. `attack`: the attack they died in.
    fn settle_deaths(&mut self, attack: Option<Attack>) {
        let first = attack.as_ref().map_or(0, |a| a.side);
        let donkeys = std::mem::take(&mut self.donkeys);
        let mut attacker = attack.as_ref().and_then(|a| self.sides[a.side].units[a.slot]);
        let mut dead: AllDead = ArrayVec::new();
        for side in [first, 1 - first] {
            for slot in (0..SLOTS).rev() {
                let u = &mut self.sides[side].units[slot];
                if u.is_some_and(|u| u.is_due()) {
                    dead.push(Dead { side, slot, unit: u.take().unwrap(), back: None });
                }
            }
        }
        for d in &dead {
            if d.unit.is(tribe::EVIL) && d.unit.card != C_HUMPTY_DUMPTY {
                let _ = self.graveyard[d.side].try_push(Grave { slot: d.slot as u8, level: card(d.unit.card).tier });
            }
        }
        // (turned into something else, he is not the one who started in the slot: `transform` forgets that)
        for d in dead.iter().filter(|d| d.unit.card == C_HUMPTY_DUMPTY && d.unit.started()) {
            self.spoils[d.side].gone[d.unit.origin as usize] = true;
        }
        if dead.is_empty() {
            if let (Some(a), Some(attacker)) = (attack, attacker) {
                self.after_attack(a.side, a.slot, &attacker);
            }
            return;
        }
        for d in &dead {
            self.saw(Event::Death { side: d.side, slot: d.slot, card: d.unit.card });
        }
        // (what is lent only changes with who is on the board, so a side that lost nobody has nothing to work out again)
        let mut lost = [0u16; 2];
        dead.iter().for_each(|d| lost[d.side] += 1);
        for side in 0..2 {
            if lost[side] > 0 {
                self.spoils[1 - side].kills += lost[side];
                self.refresh(side);
            }
        }
        // (who arrives from here on, a Slay's summon first of all, hasn't seen these deaths)
        let empty = [0, 1].map(|s| self.sides[s].units.each_ref().map(|u| u.is_none()));
        if let (Some(a), Some(attacker)) = (&attack, attacker.as_mut()) {
            self.slays(a, attacker, &mut dead);
        }
        match (attack, attacker) {
            (Some(a), Some(attacker)) if characters::acts_after_attacking(attacker.card) => {
                // Everything its own death sets off, then what it does, then the other deaths (TO-044).
                let (mut own, mut others): (AllDead, AllDead) =
                    dead.into_iter().partition(|d| (d.side, d.slot) == (a.side, a.slot));
                self.play_deaths(&mut own, empty);
                self.after_attack(a.side, a.slot, &attacker);
                self.play_deaths(&mut others, empty);
            }
            _ => self.play_deaths(&mut dead, empty),
        }
        // A bonus that ended can have been all that kept a character alive (see `kit::refresh_auras`).
        if std::mem::take(&mut self.death_due) {
            self.settle_deaths(None);
        }
        for (side, slot) in donkeys {
            self.donkey_summons(side as usize, slot as usize);
        }
    }

    /// The Slays of an attack, one after the other for each character it killed.
    fn slays(&mut self, a: &Attack, attacker: &mut Unit, dead: &mut AllDead) {
        if a.killed.is_empty() || !attacker.slays() {
            return;
        }
        // A dead attacker with a Last Breath keeps its slot from what its slays summon.
        let holds = attacker.dead && attacker.last_breaths();
        if holds {
            let nobody = Unit { dead: true, marks: mark::HOLDS_SLOT, ..Unit::new(C_TINY, false) };
            self.sides[a.side].units[a.slot] = Some(nobody);
        }
        for &t in &a.killed {
            if let Some(slain) = dead.iter().find(|d| d.side == a.enemy && d.slot == t).map(|d| d.unit) {
                self.slay(a.side, a.slot, attacker, &slain);
            }
        }
        if holds {
            self.sides[a.side].units[a.slot] = None;
        }
        // (a slayer that died slaying gives its Last Breath what its slays gave it)
        if attacker.dead {
            if let Some(d) = dead.iter_mut().find(|d| d.side == a.side && d.slot == a.slot) {
                d.unit = *attacker;
            }
        }
    }

    /// Everything one kill gives the attacker: its Slays, each as often as it triggers, and what watches them. In
    /// this order: Cursed Throne's, a golden Riverwish Mermaid's, a regular one's, its own, its hero's.
    fn slay(&mut self, side: usize, slot: usize, attacker: &mut Unit, slain: &Unit) {
        let triggers = 1 + attacker.extra_slays;
        for h in self.kits[side].treasures() {
            if self.kits[side].gives(h.id, attacker, slot) & keyword::SLAY != 0 {
                for _ in 0..triggers {
                    self.acts(side, None, h.id, Word::Slay);
                    self.treasure_slay(h, side, slot, attacker);
                    self.done();
                    self.slayed(side, slot, attacker);
                }
            }
        }
        for golden in [1, 0] {
            for _ in 0..attacker.river[golden] * triggers {
                let stats = 1 + golden as i32;
                self.acts(side, Some(slot), attacker.card, Word::Slay);
                self.slayer_gains(side, slot, attacker, (stats, stats), true);
                self.done();
                self.slayed(side, slot, attacker);
            }
        }
        if characters::own_slays(attacker.card) {
            for _ in 0..triggers {
                self.acts(side, Some(slot), attacker.card, Word::Slay);
                self.own_slay(side, slot, attacker, slain);
                self.done();
                self.slayed(side, slot, attacker);
            }
        }
        if let Some(hero) = self.kits[side].hero() {
            if self.kits[side].gives(hero.id, attacker, slot) & keyword::SLAY != 0 {
                for _ in 0..triggers {
                    self.acts(side, None, hero.id, Word::Slay);
                    self.hero_slay(hero, side, slot, attacker);
                    self.done();
                    self.slayed(side, slot, attacker);
                }
            }
        }
    }

    /// A Slay triggered: whoever reacts to that.
    fn slayed(&mut self, side: usize, slot: usize, attacker: &mut Unit) {
        self.slay_watchers(side, slot, attacker);
        for h in self.kits[side].treasures() {
            self.acts(side, None, h.id, Word::Other);
            self.treasure_slayed(h, side, slot, attacker);
            self.done();
        }
    }

    /// What deaths of one moment set off: everything that reacts to a death, then the Last Breaths. `empty`: the slots
    /// that were free once the dead had left.
    fn play_deaths(&mut self, dead: &mut [Dead], empty: [[bool; SLOTS]; 2]) {
        let steps = self.kits[0].death_steps | self.kits[1].death_steps;
        for step in 0..=LAST_DEATH_STEP {
            if step == LAST_DEATH_STEP && (self.changed[0] | self.changed[1]) & rule::BONUS_ATTACKS != 0 {
                self.note_bonus_attacks(dead, empty);
            }
            // (Wombats' Last Breath comes before the treasures that give the dead something, unlike other Last Breaths)
            if step == 2 {
                for d in dead.iter().filter(|d| wombats(&d.unit)) {
                    self.last_breaths(d);
                }
            }
            let held = steps & (1 << step) != 0;
            for d in dead.iter_mut().take_while(|_| held || step == LAST_DEATH_STEP) {
                if held {
                    self.held_see_death(step, d);
                }
                if step == LAST_DEATH_STEP {
                    if !self.sides[1 - d.side].spells.is_empty() {
                        self.spells_foe_died(1 - d.side, d);
                    }
                    self.death_watchers(d, empty[d.side]);
                }
            }
        }
        // The Last Breaths, by rank. What comes out of the hand does so after those that summon if a Time Flies is among
        // it, else after all of them.
        let hand = dead.iter().any(|d| !self.sides[d.side].hand.is_empty());
        let flies = hand && dead.iter().any(|d| self.sides[d.side].hand.iter().any(|u| u.card == C_TIME_FLIES));
        let mut left = [0u8; 2];
        for d in dead.iter().filter(|d| d.unit.last_breaths() && !wombats(&d.unit)) {
            left[d.side] += 1;
        }
        // (a side whose only Last Breaths were Wombats' has had them all)
        for side in 0..2 {
            let last = dead.iter().rev().find(|d| d.side == side && wombats(&d.unit));
            if let (0, Some(d), Some(hero)) = (left[side], last, self.kits[side].hero()) {
                self.last_breaths_over(hero, d);
            }
        }
        for rank in 0..3 {
            if rank == 2 && flies {
                self.out_of_hand(dead);
            }
            if left == [0, 0] {
                continue;
            }
            let due = |d: &&Dead| d.unit.last_breaths() && !wombats(&d.unit) && last_breath_rank(&d.unit) == rank;
            for d in dead.iter().filter(due) {
                self.last_breaths(d);
                left[d.side] -= 1;
                if left[d.side] == 0 {
                    if let Some(hero) = self.kits[d.side].hero() {
                        self.last_breaths_over(hero, d);
                    }
                }
            }
        }
        if hand && !flies {
            self.out_of_hand(dead);
        }
    }

    fn last_breaths_over(&mut self, hero: Held, d: &Dead) {
        self.acts(d.side, None, hero.id, Word::LastBreath);
        self.hero_last_breaths_over(hero, d);
        self.done();
    }

    /// The heroes and treasures of both sides that react to a death at this step.
    fn held_see_death(&mut self, step: u8, d: &mut Dead) {
        for h in self.kits[d.side].held.clone() {
            if kit::death_step(h.id) != step {
                continue;
            }
            self.acts(d.side, None, h.id, Word::Other);
            if h.hero {
                self.hero_friend_died(h, d);
            } else {
                self.treasure_friend_died(h, d);
            }
            self.done();
        }
        let foe = 1 - d.side;
        for h in self.kits[foe].treasures() {
            if kit::death_step(h.id) == step {
                self.acts(foe, None, h.id, Word::Other);
                self.treasure_foe_died(h, foe, d);
                self.done();
            }
        }
    }

    /// The Last Breaths of a character: its own, and those that a treasure gives it.
    fn last_breaths(&mut self, d: &Dead) {
        if d.unit.has(keyword::LAST_BREATH) {
            self.acts(d.side, Some(d.slot), d.unit.card, Word::LastBreath);
            self.last_breath(d);
            self.done();
        }
        if d.unit.lent_keywords & keyword::LAST_BREATH != 0 {
            for h in self.kits[d.side].treasures() {
                if self.kits[d.side].gives(h.id, &d.unit, d.slot) & keyword::LAST_BREATH != 0 {
                    self.acts(d.side, None, h.id, Word::LastBreath);
                    self.treasure_last_breath(h, d);
                    self.done();
                }
            }
        }
    }

    /// What deaths bring out of the hand: Mordred's first, then every Time Flies there is room for.
    fn out_of_hand(&mut self, dead: &[Dead]) {
        for d in dead {
            if let Some(hero) = self.kits[d.side].hero() {
                self.acts(d.side, None, hero.id, Word::Other);
                self.hero_after_last_breaths(hero, d);
                self.done();
            }
        }
        for d in dead {
            while let Some(i) = self.sides[d.side].hand.iter().position(|u| u.card == C_TIME_FLIES) {
                self.acts(d.side, None, C_TIME_FLIES, Word::Other);
                let came = self.summon_from_hand(d.side, d.slot, i);
                self.done();
                if !came {
                    break;
                }
            }
        }
    }
}
