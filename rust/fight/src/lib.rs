//! Storybook Brawl fights: two boards in, who wins and for how much out. `combat` has the rules, `cards` the card
//! database, `board` reads and writes boards as JSON, and `referee` is how a fight's random choices are made and how a
//! tool follows a fight as it happens (the tracker's Fight Replay).

pub mod board;
#[rustfmt::skip]
mod card_table;
pub mod cards;
pub mod combat;
pub mod referee;
pub mod rng;
