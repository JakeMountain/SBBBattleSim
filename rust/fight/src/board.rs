//! Boards in the format that python/python/sbbfight/__init__.py describes, with the stats the game shows.

use crate::cards::{by_id, card, tribe, CardId, Kind, *};
use crate::combat::{self, kit, old_rule, Side, Staged, Unit, NO_HERO, SLOTS};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// A number that the game's log gives as -1 where there is none.
fn from_zero<'de, D: serde::Deserializer<'de>, T: TryFrom<i64> + Default>(from: D) -> Result<T, D::Error> {
    Ok(T::try_from(i64::deserialize(from)?).unwrap_or_default())
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct JsonUnit {
    pub id: String,
    pub attack: i32,
    pub health: i32,
    pub golden: bool,
    #[serde(deserialize_with = "from_zero")]
    pub cost: u8,
    /// 1-7, in the hand 1-4; nothing inside a Captain Croc.
    #[serde(default)]
    pub position: usize,
    pub tribes: Vec<String>,
    #[serde(default, deserialize_with = "from_zero")]
    pub quest_counter: u16,
    /// For a card in the hand: its stats are its own, without what the board lends it.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub own_stats: bool,
    /// The part of its Attack and Health that is for this brawl only, for a card inside a Captain Croc.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub this_brawl: Option<(i16, i16)>,
    /// Captain Croc: whom it swallowed, with their own stats (a golden one: all that its copies did, in that order). No
    /// fight without it: the odds would leave out the summon.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub swallowed: Option<Vec<JsonUnit>>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct JsonSide {
    pub characters: Vec<JsonUnit>,
    #[serde(default)]
    pub treasures: Vec<String>,
    pub hero: String,
    #[serde(default)]
    pub spells: Vec<String>,
    #[serde(default)]
    pub hand: Vec<JsonUnit>,
    #[serde(default)]
    pub level: u8,
    #[serde(default = "full_health")]
    pub health: i32,
    #[serde(default)]
    pub everywhere: BTreeMap<String, (i32, i32)>,
    /// Out of the game: its hero does nothing.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub knocked_out: bool,
    /// Counts over the whole game, None if not known: spells cast, and Royals that Mihri upgraded.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub spells_cast: Option<u16>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub mihri_buff: Option<u16>,
    /// Names of `combat::old_rule`: the fight was played before the game changed these.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub old_rules: Vec<String>,
    /// Spells that Forking Rod doubled although they cost more than 2: a discount, which only the fight shows.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub forked_spells: Vec<String>,
    /// Those of `spells` that the player cast without buying them (Genie's Wish cast it): nothing repeats them.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub unbought_spells: Vec<String>,
    /// For tests: see `combat::Staged`.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub staged: Vec<JsonStaged>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum JsonStaged {
    /// (around which position, whom)
    Summon(usize, Vec<JsonUnit>),
    Die(usize),
    Cast(String),
}

/// What `load` says about a Captain Croc whose `swallowed` is missing.
pub const UNKNOWN_CROC: &str = "a Captain Croc without what it swallowed";

fn full_health() -> i32 {
    40
}

/// The two sides as the engine fights them, or what it can't play yet.
pub fn load(sides: [&JsonSide; 2]) -> Result<[Side; 2], String> {
    Ok(Side::from_shown([sides[0].shown()?, sides[1].shown()?]))
}

/// The other way: two sides that hold own stats, with the stats the game would show.
pub fn save(sides: [&Side; 2]) -> [JsonSide; 2] {
    let shown = Side::as_shown(sides);
    [JsonSide::new(sides[0], &shown[0]), JsonSide::new(sides[1], &shown[1])]
}

impl JsonUnit {
    /// The character, with the stats given here.
    pub fn unit(&self) -> Result<Unit, String> {
        let mut unit = Unit::new(known(&self.id, Kind::Character)?, self.golden);
        unit.attack = self.attack;
        unit.health = self.health;
        unit.cost = self.cost;
        unit.quest = self.quest_counter;
        unit.brawl = self.this_brawl.unwrap_or_default();
        unit.set_tribes(self.tribes.iter().fold(0, |m, t| m | tribe_bit(t)));
        Ok(unit)
    }

    fn new(u: &Unit, position: usize) -> JsonUnit {
        JsonUnit {
            id: card(u.card).id.into(),
            attack: u.attack.max(0),
            health: u.health,
            golden: u.golden,
            cost: u.cost,
            position,
            tribes: (0..tribe::COUNT).filter(|b| u.tribes & (1 << b) != 0).map(|b| tribe::NAMES[b].into()).collect(),
            quest_counter: u.quest,
            own_stats: false,
            this_brawl: (u.brawl != (0, 0)).then_some(u.brawl),
            swallowed: None,
        }
    }

    /// Says whom a Captain Croc holds.
    fn with_inside(mut self, u: &Unit, side: &Side) -> JsonUnit {
        if u.card == C_CAPTAIN_CROC {
            self.swallowed = Some(side.held_by(u).iter().map(|h| JsonUnit::new(h, 1).with_inside(h, side)).collect());
        }
        self
    }

    /// The unit, with what it holds put into the side's list.
    fn held_by(&self, side: &mut Side) -> Result<Unit, String> {
        let mut unit = self.unit()?;
        if unit.card == C_CAPTAIN_CROC {
            let swallowed = self.swallowed.as_ref().ok_or(UNKNOWN_CROC)?;
            // (all of them first, each with what it holds itself: one Croc's stand side by side in the list)
            let inside = swallowed.iter().map(|u| u.held_by(side)).collect::<Result<Vec<_>, _>>()?;
            for (i, u) in inside.into_iter().enumerate() {
                let number = side.put_inside(u)?;
                if i == 0 {
                    unit.holds = number;
                } else {
                    unit.holds_more += 1;
                }
            }
        }
        Ok(unit)
    }
}

/// What a character has by itself, off a side as the shop shows it: `hand` and `index` say which one. (attack, health,
/// types)
pub fn own_stats(side: &JsonSide, hand: bool, index: usize) -> Result<(i32, i32, Vec<&'static str>), String> {
    let card = if hand { side.hand.get(index) } else { side.characters.get(index) }.ok_or("no such character")?;
    let mut shown = side.clone();
    // (nothing here asks what the side's own Crocs hold)
    for u in shown.characters.iter_mut().chain(&mut shown.hand) {
        u.swallowed.get_or_insert_default();
    }
    shown.hand.clear();
    let shown = shown.shown()?;
    let unit = if hand {
        let mut unit = card.unit()?;
        if !card.own_stats {
            let (attack, health) = shown.lent_in_hand(&unit);
            (unit.attack, unit.health) = (unit.attack - attack, unit.health - health);
        }
        unit
    } else {
        let at = card.position - 1;
        let units = shown.without_lent();
        units.units[at].ok_or("no such character")?
    };
    let types = (0..tribe::COUNT).filter(|b| unit.tribes & (1 << b) != 0).map(|b| tribe::NAMES[b]);
    Ok((unit.attack.max(0), unit.health.max(1), types.collect()))
}

impl JsonSide {
    /// The side with the stats it shows.
    fn shown(&self) -> Result<Side, String> {
        let mut side = Side { level: self.level, health: self.health, ..Side::default() };
        side.hero = if self.knocked_out { NO_HERO } else { known(&self.hero, Kind::Hero)? };
        for t in &self.treasures {
            side.treasures.try_push(known(t, Kind::Treasure)?).map_err(|_| "more than 3 treasures")?;
        }
        let mut unbought: Vec<&String> = self.unbought_spells.iter().collect();
        for s in &self.spells {
            let spell = known(s, Kind::Spell)?;
            if !kit::for_the_brawl(spell) {
                continue; // (it did what it does in the shop)
            }
            // Forking Rod and Wand of Weirding cast a spell again when you buy it. Loki can't buy any.
            let listed = unbought.iter().position(|u| *u == s).map(|i| unbought.swap_remove(i));
            let bought = listed.is_none() && side.hero != H_LOKI;
            let again = |(i, &t): (usize, &CardId)| {
                let too = t == T_WAND_OF_WEIRDING
                    || t == T_FORKING_ROD && (card(spell).cost <= 2 || self.forked_spells.contains(s));
                if too && bought {
                    kit::times(side.hero, &side.treasures, i)
                } else {
                    0
                }
            };
            let casts = 1 + side.treasures.iter().enumerate().map(again).sum::<i32>();
            for _ in 0..casts {
                side.spells.try_push(spell).map_err(|_| "too many spells")?;
            }
        }
        for u in &self.characters {
            if !(1..=SLOTS).contains(&u.position) {
                return Err(format!("bad position {}", u.position));
            }
            let unit = u.held_by(&mut side)?;
            side.units[u.position - 1] = Some(unit);
        }
        // The hand matters only for what comes out of it. All that is given counts: what a log shows of a hand can be more
        // than the game's 4 places (a card that left it unseen), and a Time Flies may be the last. `waiting`: the cards in it whose stats are as the shop shows them.
        let mut waiting = Vec::new();
        let flies = card(C_TIME_FLIES).id;
        if side.hero == H_MORDRED || self.hand.iter().any(|u| u.id == flies) {
            for u in self.hand.iter().filter(|u| u.id.starts_with("SBB_CHARACTER")) {
                let mut unit = u.held_by(&mut side)?;
                unit.origin = u.position.min(SLOTS) as u8;
                if !u.own_stats {
                    waiting.push(side.hand.len());
                }
                side.hand.push(unit);
            }
        }
        for s in &self.staged {
            let slot = |position: usize| match position {
                1..=SLOTS => Ok(position as u8 - 1),
                _ => Err(format!("bad position {position}")),
            };
            side.staged.push(match s {
                JsonStaged::Summon(at, units) => {
                    Staged::Summon(slot(*at)?, units.iter().map(JsonUnit::unit).collect::<Result<_, _>>()?)
                }
                JsonStaged::Die(at) => Staged::Die(slot(*at)?),
                JsonStaged::Cast(spell) => Staged::Cast(known(spell, Kind::Spell)?),
            });
        }
        for (t, &bonus) in &self.everywhere {
            side.everywhere[tribe_bit(t).trailing_zeros() as usize % tribe::COUNT] = bonus;
        }
        // (not known for a real opponent: then no more than its Scions of the Storm can show)
        let scions = side.units.iter().flatten().filter(|u| u.card == C_SCION_OF_THE_STORM);
        let bound = scions.map(|u| {
            let (attack, health) = card(u.card).stats(u.golden);
            (u.attack - attack).min(u.health - health).max(0) / (2 * u.times())
        });
        side.spells_cast = self.spells_cast.unwrap_or(bound.min().unwrap_or(0) as u16);
        side.royals_upgraded = match self.mihri_buff {
            Some(n) => n,
            None if side.hero == H_MIHRI_KING_LION => return Err("Mihri without mihri_buff".into()),
            None => 0,
        };
        for at in waiting {
            let (attack, health) = side.lent_in_hand(&side.hand[at]);
            let u = &mut side.hand[at];
            (u.attack, u.health) = ((u.attack - attack).max(0), (u.health - health).max(1));
        }
        for name in &self.old_rules {
            let rule =
                old_rule::NAMES.iter().find(|r| r.0 == name).ok_or_else(|| format!("unknown old rule {name}"))?;
            side.old_rules |= rule.1;
        }
        Ok(side)
    }

    fn new(side: &Side, shown: &[Option<Unit>; SLOTS]) -> JsonSide {
        let hand = side.hand.iter().enumerate();
        let everywhere = side.everywhere.iter().enumerate().filter(|e| *e.1 != (0, 0));
        JsonSide {
            characters: shown
                .iter()
                .enumerate()
                .filter_map(|(i, u)| u.as_ref().map(|u| JsonUnit::new(u, i + 1).with_inside(u, side)))
                .collect(),
            treasures: side.treasures.iter().map(|&t| card(t).id.into()).collect(),
            hero: card(side.hero).id.into(),
            spells: side.spells.iter().map(|&s| card(s).id.into()).collect(),
            hand: hand
                .map(|(i, u)| JsonUnit { own_stats: true, ..JsonUnit::new(u, i + 1).with_inside(u, side) })
                .collect(),
            level: side.level,
            health: side.health,
            everywhere: everywhere.map(|(b, &bonus)| (tribe::NAMES[b].into(), bonus)).collect(),
            knocked_out: false,
            spells_cast: Some(side.spells_cast),
            mihri_buff: (side.hero == H_MIHRI_KING_LION).then_some(side.royals_upgraded),
            forked_spells: Vec::new(),
            unbought_spells: side.spells.iter().map(|&s| card(s).id.into()).collect(), // (each cast is listed)
            staged: Vec::new(),
            old_rules: old_rule::NAMES.iter().filter(|r| side.old_rules & r.1 != 0).map(|r| r.0.into()).collect(),
        }
    }
}

impl Side {
    /// What a Captain Croc of this side holds.
    pub fn held_by(&self, croc: &Unit) -> &[Unit] {
        match croc.holds as usize {
            0 => &[],
            first => &self.inside[first - 1..first + croc.holds_more as usize],
        }
    }

    fn put_inside(&mut self, u: Unit) -> Result<u8, String> {
        self.inside.push(u);
        u8::try_from(self.inside.len()).map_err(|_| "too many swallowed characters".into())
    }
}

/// The card of that id, if the engine can fight with it.
fn known(id: &str, kind: Kind) -> Result<CardId, String> {
    let found = by_id(id).filter(|&c| card(c).kind == kind).ok_or_else(|| format!("unknown card {id}"))?;
    if combat::done(found) {
        Ok(found)
    } else {
        Err(format!("not played yet: {}", card(found).name))
    }
}

fn tribe_bit(name: &str) -> u16 {
    tribe::NAMES.iter().position(|n| *n == name).map_or(0, |b| 1 << b)
}
