//! Logic of the board D4, a drive for four step motors. No part of the chip appears here, so everything can be tested on any computer.
//!
//! [`motor::Motor`] turns one motor: current, field angle, place. [`axis::Axis`] is one motor for the control program, after CiA 402, with its brake and its faults.
//! [`board::Board`] holds four axes, the supply, the temperatures and the list of objects. [`bus::Bus`] is the EtherCAT side: states, mailbox, process data.
//! [`lan9252::Chip`] talks to the network chip, [`memory`] is what this chip has to find in the memory beside it. [`sense`] turns the numbers of the converters
//! into amperes, volts and degrees.
//!
//! Nothing here has run on a real board.
#![cfg_attr(not(test), no_std)]

pub mod axis;
pub mod board;
pub mod bus;
pub mod lan9252;
pub mod maths;
pub mod memory;
pub mod motor;
pub mod sense;

/// Calls of [`board::Board::fast`] in a second: the switching frequency of the bridges.
pub const RATE: u32 = 25_000;
/// Time between two targets of the control program.
pub const CYCLE: f32 = 0.004;
