//! Who makes the random choices of a fight and hears what happens in it.
//!
//! Every random choice of a fight is asked of its `Referee`. For odds that is an `Rng`, which draws and doesn't listen:
//! then nothing of this costs anything, because the fight is compiled for it without the reports. A tool that follows a
//! fight (the tracker's Fight Replay) is a referee that listens (`LISTENS`), and can answer each question with what
//! really happened in a logged fight.

use crate::cards::CardId;
use crate::combat::Side;
use crate::rng::Rng;

/// What kind of doing it is, for tools that show it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Word {
    LastBreath,
    Slay,
    Spell,
    Other,
}

/// A card that is doing something: a character (`slot`: where it stands, or stood when it died), a hero, a treasure or a
/// spell of side `side`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Actor {
    pub side: usize,
    pub slot: Option<usize>,
    pub card: CardId,
    pub word: Word,
}

/// Something that happened. Slots are 0-6. `by`: the card that did it, None if it is the one acting now (`Acts`).
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Event {
    /// The blows are about to land: everything that plays before them is over.
    Attack {
        side: usize,
        slot: usize,
        enemy: usize,
        target: usize,
    },
    /// A character took damage.
    Damage {
        side: usize,
        slot: usize,
        amount: i32,
        by: Option<CardId>,
    },
    /// A character left the board, dead.
    Death {
        side: usize,
        slot: usize,
        card: CardId,
    },
    /// A new character stands in this slot.
    Summon {
        side: usize,
        slot: usize,
    },
    /// The character in this slot, which was a `was`, is another one now.
    Transform {
        side: usize,
        slot: usize,
        was: CardId,
    },
    /// A spell is cast during the brawl, at its start included.
    Cast {
        side: usize,
        spell: CardId,
    },
    /// An ability plays: everything until its `ActsNoMore` is its doing, what it sets off included (each with its own
    /// `Acts`). Many change nothing.
    Acts(Actor),
    ActsNoMore,
}

pub trait Referee {
    /// Does it listen? If not, `saw` is never called, and the fight doesn't even gather what it would say.
    const LISTENS: bool;

    /// Neither side has more "attack first" effects: who does, 0 or 1?
    fn first(&mut self) -> usize;

    /// The character an attack goes at (`sides`: how things stand), among the slots `of` (never none) of side `side`.
    fn target(&mut self, sides: &[Side; 2], side: usize, of: &[usize]) -> usize;

    /// One of these characters of side `side`, for what acts now. Never asked about none.
    fn character(&mut self, sides: &[Side; 2], side: usize, of: &[usize]) -> usize;

    /// Two of these characters (or all, if they are fewer) of side `side`, in the order they get it: puts them first.
    fn two_characters(&mut self, sides: &[Side; 2], side: usize, of: &mut [usize]);

    /// One of these cards (never none), all as likely: a random summon, transform or spell.
    fn card(&mut self, of: &[CardId]) -> CardId;

    /// `card` among `count` cards (never none) that are only listed if asked for: gives its number.
    fn nth_card(&mut self, count: usize, list: impl FnOnce() -> Vec<CardId>) -> usize;

    /// Puts what acts at one moment in the order it acts in, where the game leaves that to chance. `actor` says who each
    /// of them is.
    fn order<T: Copy>(&mut self, of: &mut [T], actor: impl Fn(&T) -> Actor);

    /// Something happened, and `sides` is how things stand now.
    fn saw(&mut self, sides: &[Side; 2], event: Event);
}

impl Referee for Rng {
    const LISTENS: bool = false;

    #[inline]
    fn first(&mut self) -> usize {
        self.below(2)
    }

    #[inline]
    fn target(&mut self, _: &[Side; 2], _: usize, of: &[usize]) -> usize {
        of[self.below(of.len())]
    }

    #[inline]
    fn character(&mut self, _: &[Side; 2], _: usize, of: &[usize]) -> usize {
        of[self.below(of.len())]
    }

    #[inline]
    fn two_characters(&mut self, _: &[Side; 2], _: usize, of: &mut [usize]) {
        self.shuffle(of);
    }

    #[inline]
    fn card(&mut self, of: &[CardId]) -> CardId {
        of[self.below(of.len())]
    }

    #[inline]
    fn nth_card(&mut self, count: usize, _: impl FnOnce() -> Vec<CardId>) -> usize {
        self.below(count)
    }

    #[inline]
    fn order<T: Copy>(&mut self, of: &mut [T], _: impl Fn(&T) -> Actor) {
        self.shuffle(of);
    }

    #[inline]
    fn saw(&mut self, _: &[Side; 2], _: Event) {}
}
