//! Motors made in the Assembler: the field between the teeth, the step motor around it, the servo, and heat.
//!
//! `steel` holds the curve of the electrical steel, `teeth` solves the field of one tooth pitch, `hybrid` builds a
//! whole step motor from it, `servo` works out the motors with magnets on the rotor, `made` reads the tables of design/Motors.

pub mod hybrid;
pub mod made;
pub mod servo;
pub mod steel;
pub mod teeth;

pub const MU0: f64 = 4e-7 * std::f64::consts::PI;
