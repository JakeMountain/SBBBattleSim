//! One fight for a Python object that follows it: it hears everything that happens (`saw`), and is asked for every random
//! choice (`choose`). What it is told and asked is described in python/sbbfight/__init__.py.

use crate::{guarded, types, Boards};
use pyo3::prelude::*;
use pyo3::types::PyDict;
use sbb_fight::cards::{card, tribe, CardId, C_CAPTAIN_CROC};
use sbb_fight::combat::{fight_with, Side, Unit, SLOTS};
use sbb_fight::referee::{Actor, Event, Referee, Word};
use sbb_fight::rng::Rng;

/// (player, position 1-7 or None, card id)
type Who<'a> = (&'a str, Option<usize>, &'static str);

struct Watcher<'py, 'a> {
    watcher: &'a Bound<'py, PyAny>,
    players: &'a [String; 2],
    /// Makes the choices that the watcher leaves open.
    rng: Rng,
    /// What is acting now, the outermost first.
    acting: Vec<Actor>,
    /// The first thing that went wrong in Python. From then on the fight plays out without it.
    failed: Option<PyErr>,
}

impl<'py, 'a> Watcher<'py, 'a> {
    fn who(&self, a: &Actor) -> Who<'a> {
        (&self.players[a.side], a.slot.map(|s| s + 1), card(a.card).id)
    }

    fn at(&self, sides: &[Side; 2], side: usize, slot: usize) -> Who<'a> {
        let id = sides[side].units[slot].map_or("", |u| card(u.card).id);
        (&self.players[side], Some(slot + 1), id)
    }

    /// Asks which one of the options it is: its number. None, or anything that is no such number: left to chance.
    fn ask<T: IntoPyObject<'py>>(&mut self, kind: &str, options: Vec<T>) -> usize {
        let count = options.len();
        if count > 1 && self.failed.is_none() {
            let by = self.acting.last().map(|a| self.who(a));
            let answer = self.watcher.call_method1("choose", (kind, by, options));
            match answer.and_then(|a| a.extract::<Option<usize>>()) {
                Ok(Some(i)) if i < count => return i,
                Ok(_) => {}
                Err(e) => self.failed = Some(e),
            }
        }
        self.rng.below(count)
    }

    fn tell<T: IntoPyObject<'py>>(&mut self, sides: &[Side; 2], kind: &str, what: T) {
        if self.failed.is_some() {
            return;
        }
        let mut board: Vec<(Who, i32, i32)> = Vec::with_capacity(2 * SLOTS);
        for (side, s) in sides.iter().enumerate() {
            for (slot, u) in s.units.iter().enumerate() {
                if let Some(u) = u.filter(|u| !u.is_dead()) {
                    board.push((self.at(sides, side, slot), u.shown_attack(), u.current_health()));
                }
            }
        }
        if let Err(e) = self.watcher.call_method1("saw", (kind, what, board)) {
            self.failed = Some(e);
        }
    }
}

impl Referee for Watcher<'_, '_> {
    const LISTENS: bool = true;

    fn first(&mut self) -> usize {
        self.ask("first", self.players.iter().map(String::as_str).collect())
    }

    fn target(&mut self, sides: &[Side; 2], side: usize, of: &[usize]) -> usize {
        of[self.ask("target", of.iter().map(|&slot| self.at(sides, side, slot)).collect())]
    }

    fn character(&mut self, sides: &[Side; 2], side: usize, of: &[usize]) -> usize {
        of[self.ask("character", of.iter().map(|&slot| self.at(sides, side, slot)).collect())]
    }

    fn two_characters(&mut self, sides: &[Side; 2], side: usize, of: &mut [usize]) {
        for i in 0..of.len().min(2) {
            let rest = of[i..].iter().map(|&slot| self.at(sides, side, slot)).collect();
            let at = i + self.ask("character", rest);
            of[i..=at].rotate_right(1);
        }
    }

    fn card(&mut self, of: &[CardId]) -> CardId {
        of[self.ask("card", of.iter().map(|&c| card(c).id).collect())]
    }

    fn nth_card(&mut self, _: usize, list: impl FnOnce() -> Vec<CardId>) -> usize {
        self.ask("card", list().iter().map(|&c| card(c).id).collect())
    }

    fn order<T: Copy>(&mut self, of: &mut [T], actor: impl Fn(&T) -> Actor) {
        for i in 0..of.len() {
            let rest = of[i..].iter().map(|t| self.who(&actor(t))).collect();
            let at = i + self.ask("order", rest);
            of[i..=at].rotate_right(1);
        }
    }

    fn saw(&mut self, sides: &[Side; 2], event: Event) {
        let source = |w: &Self, by: Option<CardId>| by.or(w.acting.last().map(|a| a.card)).map_or("", |c| card(c).id);
        let types_at = |side: usize, slot: usize| types(sides[side].units[slot].map_or(0, |u: Unit| u.types_here()));
        match event {
            Event::Attack { side, slot, enemy, target } => {
                let ranged = sides[side].units[slot].is_some_and(|u| u.is_ranged());
                let what = (self.at(sides, side, slot), self.at(sides, enemy, target), ranged);
                self.tell(sides, "attack", what);
            }
            Event::Damage { side, slot, amount, by } => {
                self.tell(sides, "damage", (source(self, by), self.at(sides, side, slot), amount));
            }
            Event::Death { side, slot, card: id } => {
                let who: Who = (&self.players[side], Some(slot + 1), card(id).id);
                self.tell(sides, "death", (who,));
            }
            Event::Summon { side, slot } => {
                self.tell(sides, "summon", (self.at(sides, side, slot), types_at(side, slot)));
            }
            Event::Transform { side, slot, was } => {
                let old: Who = (&self.players[side], Some(slot + 1), card(was).id);
                self.tell(sides, "transform", (old, self.at(sides, side, slot), types_at(side, slot)));
            }
            Event::Cast { side, spell } => {
                let caster: &str = &self.players[side];
                self.tell(sides, "spell", (caster, card(spell).id));
            }
            Event::Acts(actor) => {
                let word = match actor.word {
                    Word::LastBreath => "Last Breath",
                    Word::Slay => "Slay",
                    Word::Spell => "Spell",
                    Word::Other => "",
                };
                self.acting.push(actor);
                self.tell(sides, "acts", (self.who(&actor), word));
            }
            Event::ActsNoMore => {
                self.acting.pop();
                self.tell(sides, "done", ());
            }
        }
    }
}

/// A side as the fight left it.
fn end_of<'py>(py: Python<'py>, side: &Side, start: &Side) -> PyResult<Bound<'py, PyDict>> {
    let out = PyDict::new(py);
    let show = |u: &Unit, position: usize| -> PyResult<Bound<'py, PyDict>> {
        let c = PyDict::new(py);
        c.set_item("id", card(u.card).id)?;
        c.set_item("position", position)?;
        c.set_item("attack", u.shown_attack())?;
        c.set_item("health", u.current_health())?;
        c.set_item("max_health", u.max_health())?;
        c.set_item("golden", u.golden)?;
        c.set_item("cost", u.cost)?;
        c.set_item("tribes", types(u.types_here()))?;
        c.set_item("quest_counter", u.quest)?;
        Ok(c)
    };
    let board = side.units.iter().enumerate().filter_map(|(slot, u)| Some((slot + 1, u.filter(|u| !u.is_dead())?)));
    out.set_item("characters", board.map(|(at, u)| show(&u, at)).collect::<PyResult<Vec<_>>>()?)?;
    out.set_item("hand", side.hand.iter().enumerate().map(|(i, u)| show(u, i + 1)).collect::<PyResult<Vec<_>>>()?)?;
    let everywhere = PyDict::new(py);
    for (bit, &bonus) in side.everywhere.iter().enumerate().filter(|e| *e.1 != (0, 0)) {
        everywhere.set_item(tribe::NAMES[bit], bonus)?;
    }
    out.set_item("everywhere", everywhere)?;
    // What each Captain Croc it started with held, with the stats that last.
    let held = PyDict::new(py);
    for (slot, u) in start.units.iter().enumerate() {
        if let Some(croc) = u.as_ref().filter(|u| u.card == C_CAPTAIN_CROC) {
            let lasting = |u: &Unit| (u.attack - u.brawl.0 as i32, u.health - u.brawl.1 as i32);
            held.set_item(slot + 1, side.held_by(croc).iter().map(lasting).collect::<Vec<_>>())?;
        }
    }
    out.set_item("swallowed", held)?;
    Ok(out)
}

/// (winner or None, damage, {player: how its side stands at the end})
type Watched<'py> = (Option<String>, i32, Bound<'py, PyDict>);

#[pyfunction]
#[pyo3(signature = (boards, watcher, seed, turns=None))]
pub fn watch<'py>(
    py: Python<'py>,
    boards: &str,
    watcher: &Bound<'py, PyAny>,
    seed: u64,
    turns: Option<u32>,
) -> PyResult<Watched<'py>> {
    let Boards { players, sides } = Boards::read(boards)?;
    let mut referee = Watcher { watcher, players: &players, rng: Rng::new(seed), acting: Vec::new(), failed: None };
    let (outcome, end) = guarded(|| fight_with(&sides[0], &sides[1], &mut referee, turns.unwrap_or(u32::MAX)))?;
    referee.tell(&end, "end", ());
    if let Some(e) = referee.failed {
        return Err(e);
    }
    let boards = PyDict::new(py);
    for s in 0..2 {
        boards.set_item(&players[s], end_of(py, &end[s], &sides[s])?)?;
    }
    Ok((outcome.winner.map(|w| players[w].clone()), outcome.damage, boards))
}
