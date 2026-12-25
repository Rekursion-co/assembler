//! Checks and physical simulation of the assembler.
//!
//! `table` reads the tables of the design, `judge` holds a result, `models` calculates with formulas and data sheets,
//! `physics` simulates motors, supplies, heat, vacuum and the frame, `scenes` lets the control program drive them,
//! `faults` plants faults, `runner` runs every check of the registry, `picture` draws the solder curve.

pub mod faults;
pub mod judge;
pub mod models;
pub mod physics;
pub mod picture;
pub mod runner;
pub mod scenes;
pub mod table;
