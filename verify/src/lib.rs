//! Checks and physical simulation of the assembler.
//!
//! `table` reads the tables of the design, `judge` holds a result, `models` calculates with formulas and data sheets,
//! `geometry` looks for collisions and for screws that do not fit,
//! `physics` simulates motors, supplies, heat, vacuum and the frame, `scenes` lets the control program drive them,
//! `magnetics` holds the magnetic circuits of the motors that the Assembler makes itself.
//! `faults` plants faults, `runner` runs every check of the registry, `picture` draws the solder curve.

pub mod faults;
pub mod geometry;
pub mod judge;
pub mod magnetics;
pub mod models;
pub mod physics;
pub mod picture;
pub mod runner;
pub mod scenes;
pub mod table;
