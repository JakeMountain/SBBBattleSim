//! The engine for Python: `simulate` plays a fight many times for its odds, `watch` plays it once for a Python object that
//! follows it and may make its random choices, `own_stats` says what a character has by itself. The Python side, with the
//! documentation, is python/sbbfight/__init__.py.

mod count;
mod watch;

use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use sbb_fight::board::{self, JsonSide};
use sbb_fight::cards::{by_id, card, keyword, tribe, CardId, Kind, CARDS, C_TINY, T_FANCY_PANTS};
use sbb_fight::combat::{done, for_the_brawl, Side, NO_HERO};
use std::panic::{catch_unwind, AssertUnwindSafe};

pyo3::create_exception!(sbbfight, UnknownCroc, pyo3::exceptions::PyException);

/// The two boards of a fight, as [[player id, side], [player id, side]] in JSON.
pub struct Boards {
    pub players: [String; 2],
    pub sides: [Side; 2],
}

/// Cards the engine has never heard of, or whose part in fights it doesn't have yet (a patch brought them), fight as what they can be without their text: a character
/// with the stats it shows, a hero or treasure that does nothing. The odds are then about right, where an error is none.
fn plain_if_unknown(side: &mut JsonSide) {
    let known = |id: &str, kind: Kind| by_id(id).is_some_and(|c| card(c).kind == kind && done(c));
    let plain = |id: &mut String, kind: Kind, instead: u16| {
        if !known(id, kind) {
            *id = card(instead).id.into();
        }
    };
    fn everyone<'a>(units: impl Iterator<Item = &'a mut board::JsonUnit>, plain: &impl Fn(&mut String)) {
        for u in units {
            plain(&mut u.id);
            everyone(u.swallowed.iter_mut().flatten(), plain);
        }
    }
    everyone(side.characters.iter_mut().chain(&mut side.hand), &|id| plain(id, Kind::Character, C_TINY));
    plain(&mut side.hero, Kind::Hero, NO_HERO);
    side.treasures.iter_mut().for_each(|t| plain(t, Kind::Treasure, T_FANCY_PANTS));
    side.spells.retain(|s| known(s, Kind::Spell));
}

fn error(text: String) -> PyErr {
    if text == board::UNKNOWN_CROC {
        UnknownCroc::new_err(text)
    } else {
        PyValueError::new_err(text)
    }
}

/// A mistake in the engine is an ordinary error for its caller. (PyO3 would raise a PanicException, which `except
/// Exception` doesn't catch: it would end the thread that asked.)
fn guarded<T>(work: impl FnOnce() -> T) -> PyResult<T> {
    catch_unwind(AssertUnwindSafe(work)).map_err(|panic| {
        let text = panic.downcast_ref::<String>().cloned();
        let text = text.or_else(|| panic.downcast_ref::<&str>().map(|s| s.to_string()));
        PyRuntimeError::new_err(format!("the fight engine failed: {}", text.unwrap_or_default()))
    })
}

impl Boards {
    fn read(json: &str) -> PyResult<Boards> {
        let given: Vec<(String, JsonSide)> = serde_json::from_str(json).map_err(|e| error(e.to_string()))?;
        let Ok([mut a, mut b]) = <[_; 2]>::try_from(given) else {
            return Err(error("a fight has two players".into()));
        };
        plain_if_unknown(&mut a.1);
        plain_if_unknown(&mut b.1);
        let sides = guarded(|| board::load([&a.1, &b.1]))?.map_err(error)?;
        Ok(Boards { players: [a.0, b.0], sides })
    }
}

/// (winner or None, damage, how often) of each result, and for each player the sums of `count::NAMES`.
type Odds = (Vec<(Option<String>, i32, u32)>, Vec<Vec<u64>>);

#[pyfunction]
fn simulate(py: Python<'_>, boards: &str, fights: u32, seed: u64, threads: usize) -> PyResult<Odds> {
    let boards = Boards::read(boards)?;
    let (results, counts) = py.detach(|| guarded(|| count::simulate(&boards.sides, fights, seed, threads)))?;
    let name = |w: Option<usize>| w.map(|w| boards.players[w].clone());
    Ok((
        results.into_iter().map(|((winner, damage), n)| (name(winner), damage, n)).collect(),
        counts.into_iter().map(|c| c.to_vec()).collect(),
    ))
}

#[pyfunction]
fn own_stats(side: &str, hand: bool, index: usize) -> PyResult<(i32, i32, Vec<&'static str>)> {
    let mut side: JsonSide = serde_json::from_str(side).map_err(|e| error(e.to_string()))?;
    plain_if_unknown(&mut side);
    guarded(|| board::own_stats(&side, hand, index))?.map_err(error)
}

/// (id, name, kind, level, cost, types, keywords, whether its part in fights is played) of every card the engine knows.
type CardFacts = (&'static str, &'static str, &'static str, u8, u8, Vec<&'static str>, Vec<&'static str>, bool, bool);

#[pyfunction]
fn cards() -> Vec<CardFacts> {
    const KEYWORDS: [(u8, &str); 6] = [
        (keyword::FLYING, "flying"),
        (keyword::RANGED, "ranged"),
        (keyword::SLAY, "slay"),
        (keyword::LAST_BREATH, "last breath"),
        (keyword::SUPPORT, "support"),
        (keyword::QUEST, "quest"),
    ];
    let facts = CARDS.iter().enumerate().map(|(i, c)| {
        let kind = match c.kind {
            Kind::Character => "character",
            Kind::Spell => "spell",
            Kind::Treasure => "treasure",
            Kind::Hero => "hero",
        };
        let keywords = KEYWORDS.iter().filter(|k| c.keywords & k.0 != 0).map(|k| k.1).collect();
        let waits = c.kind == Kind::Spell && for_the_brawl(i as CardId);
        (c.id, c.name, kind, c.tier, c.cost, types(c.tribes), keywords, done(i as CardId), waits)
    });
    facts.collect()
}

pub fn types(bits: u16) -> Vec<&'static str> {
    (0..tribe::COUNT).filter(|b| bits & (1 << b) != 0).map(|b| tribe::NAMES[b]).collect()
}

#[pymodule]
fn _engine(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(simulate, m)?)?;
    m.add_function(wrap_pyfunction!(watch::watch, m)?)?;
    m.add_function(wrap_pyfunction!(own_stats, m)?)?;
    m.add_function(wrap_pyfunction!(cards, m)?)?;
    m.add("UnknownCroc", m.py().get_type::<UnknownCroc>())?;
    m.add("VERSION", env!("CARGO_PKG_VERSION"))?;
    m.add("COUNTS", count::NAMES.to_vec())
}
