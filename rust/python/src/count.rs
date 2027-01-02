//! A fight played many times: how often each result came up, and what the overlay shows beside the odds (how far quests
//! get, how many characters are summoned).

use sbb_fight::cards::*;
use sbb_fight::combat::{fight_with, Side};
use sbb_fight::referee::{Actor, Event, Referee, Word};
use sbb_fight::rng::Rng;
use std::collections::BTreeMap;
use std::panic::resume_unwind;

/// What is counted for each player, in the order of `Counts`.
pub const NAMES: [&str; 9] = [
    "summons",
    "brave_princess_slays",
    "cinder_ella_spells",
    "egg_broke",
    "hercules_damage",
    "lancelot_done",
    "nutcracker_hits",
    "polywoggle_slew",
    "prized_pig_survived",
];
pub type Counts = [u64; NAMES.len()];

type Results = BTreeMap<(Option<usize>, i32), u32>;

/// Draws like the `Rng` in it, and counts.
struct Counter {
    rng: Rng,
    now: [Counts; 2],
}

impl Referee for Counter {
    const LISTENS: bool = true;

    fn first(&mut self) -> usize {
        self.rng.first()
    }
    fn target(&mut self, sides: &[Side; 2], side: usize, of: &[usize]) -> usize {
        self.rng.target(sides, side, of)
    }
    fn character(&mut self, sides: &[Side; 2], side: usize, of: &[usize]) -> usize {
        self.rng.character(sides, side, of)
    }
    fn two_characters(&mut self, sides: &[Side; 2], side: usize, of: &mut [usize]) {
        self.rng.two_characters(sides, side, of)
    }
    fn card(&mut self, of: &[CardId]) -> CardId {
        self.rng.card(of)
    }
    fn nth_card(&mut self, count: usize, list: impl FnOnce() -> Vec<CardId>) -> usize {
        self.rng.nth_card(count, list)
    }
    fn order<T: Copy>(&mut self, of: &mut [T], actor: impl Fn(&T) -> Actor) {
        self.rng.order(of, actor)
    }

    #[inline]
    fn saw(&mut self, _: &[Side; 2], event: Event) {
        match event {
            Event::Summon { side, .. } => self.now[side][0] += 1,
            Event::Acts(a) => match (a.card, a.word) {
                (C_BRAVE_PRINCESS, Word::Slay) => self.now[a.side][1] += 1,
                (C_CINDER_ELLA, Word::Other) => self.now[a.side][2] += 1,
                (C_POLYWOGGLE, Word::Slay) => self.now[a.side][7] = 1,
                _ => {}
            },
            Event::Death { side, card: C_HUMPTY_DUMPTY, .. } => self.now[side][3] = 1,
            // (a blow lands on one side, and Hercules is on the other)
            Event::Damage { side, amount, by: Some(C_HERCULES), .. } => self.now[1 - side][4] += amount as u64,
            _ => {}
        }
    }
}

pub fn simulate(sides: &[Side; 2], fights: u32, seed: u64, threads: usize) -> (Results, [Counts; 2]) {
    let threads = threads.clamp(1, 64) as u32;
    let share = |i: u32| fights / threads + (i < fights % threads) as u32;
    let parts: Vec<_> = std::thread::scope(|scope| {
        let started: Vec<_> = (0..threads).map(|i| scope.spawn(move || play(sides, share(i), seed, i))).collect();
        started.into_iter().map(|t| t.join().unwrap_or_else(|panic| resume_unwind(panic))).collect()
    });
    let (mut results, mut counts) = (Results::new(), [Counts::default(); 2]);
    for (r, c) in parts {
        r.into_iter().for_each(|(key, n)| *results.entry(key).or_default() += n);
        for (all, part) in counts.iter_mut().flatten().zip(c.iter().flatten()) {
            *all += part;
        }
    }
    (results, counts)
}

fn play(sides: &[Side; 2], fights: u32, seed: u64, thread: u32) -> (Results, [Counts; 2]) {
    let mut referee = Counter { rng: Rng::stream(seed, thread as u64), now: Default::default() };
    let (mut results, mut counts) = (Results::new(), [Counts::default(); 2]);
    // what the quests of these cards came closer to their end
    let progress = |s: usize, of: CardId, left: &[u16]| -> u64 {
        let quests = sides[s].units.iter().zip(left);
        quests.filter_map(|(u, &left)| u.filter(|u| u.card == of).map(|u| (u.quest - left) as u64)).sum()
    };
    for _ in 0..fights {
        referee.now = Default::default();
        let (outcome, end) = fight_with(&sides[0], &sides[1], &mut referee, u32::MAX);
        *results.entry((outcome.winner, outcome.damage)).or_default() += 1;
        for s in 0..2 {
            let now = &mut referee.now[s];
            now[5] = progress(s, C_LANCELOT, &outcome.spoils[s].quest).min(1);
            now[6] = progress(s, C_THE_NUTCRACKER, &outcome.spoils[s].quest);
            now[8] = end[s].units.iter().flatten().any(|u| u.card == C_PRIZED_PIG) as u64;
            counts[s].iter_mut().zip(now).for_each(|(all, n)| *all += *n);
        }
    }
    (results, counts)
}
