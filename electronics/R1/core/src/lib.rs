//! What the rail board R1 decides, without any register of a chip. The program for the chip is in `../chip`.
//!
//! One board answers on the RS485 line as several bought modules at their old addresses. [`bus`] knows their registers, [`setup`] says which old channel
//! sits on which pin, [`board`] keeps the outputs and switches the dangerous ones off when the line goes silent, [`analog`] turns voltages into numbers.
#![cfg_attr(not(test), no_std)]

pub mod analog;
pub mod board;
pub mod bus;
pub mod setup;

/// Digital inputs, analog inputs, current outputs and bridges of a full board.
pub const INPUTS: usize = 32;
pub const ANALOG: usize = 10;
pub const CURRENTS: usize = 6;
pub const BRIDGES: usize = 8;
/// Most old modules on one board, and channels of each.
pub const MODULES: usize = 6;
pub const CHANNELS: usize = 8;
