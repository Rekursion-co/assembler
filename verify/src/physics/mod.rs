//! The simulated factory: motors, screws, brakes, supplies, heat, vacuum and the steel frame.
//!
//! `world` joins everything and can be driven by the real control program through `ffi`. `events`, `margin`, `power`
//! and `recipe` ask single questions and need no control program. The physical values stand in physics/parameters.csv,
//! each with its source, its lowest and highest likely value and the trial that measures it.

pub mod brick;
pub mod coil;
pub mod drives;
pub mod events;
pub mod ffi;
pub mod frame;
pub mod heat;
pub mod light_beam;
pub mod margin;
pub mod motors;
pub mod nest;
pub mod oscillator;
pub mod plan;
pub mod power;
pub mod recipe;
pub mod single;
pub mod stepper;
pub mod triangulation;
pub mod vacuum;
pub mod values;
pub mod world;

use crate::table::Design;

/// The inputs of a simulation: the design, the plan of the control program, the physical values.
pub struct Case<'a> {
    pub d: &'a Design,
    pub plan: plan::Plan,
    pub p: values::Values,
    pub clamped: Vec<String>, // circuits with a brake chopper and a resistor
}

impl<'a> Case<'a> {
    /// case: likely or bad. machines: all if there are none.
    pub fn new(d: &'a Design, case: &str, machines: &[String]) -> Case<'a> {
        Case { d, plan: plan::Plan::read(d, machines), p: values::Values::new(d, case), clamped: clamped(d) }
    }

    pub fn motors(&self) -> motors::Motors {
        motors::Motors::new(self.d, &self.plan, &self.p)
    }

    pub fn drives(&self) -> drives::Drives {
        drives::Drives::new(self.motors(), &self.p, &self.clamped)
    }
}

/// Only a chopper or resistor that stands on the buying list counts.
fn clamped(d: &Design) -> Vec<String> {
    let drives = d.rows("Electrical/drives.csv");
    let buy = d.rows("Electrical/terminals_to_buy.csv");
    let lines: Vec<String> = buy.iter().map(|r| r["item"].to_lowercase()).filter(|i| i.contains("resistor")).collect();
    let (servo, step) = (lines.iter().any(|l| l.contains("servo")), lines.iter().any(|l| l.contains("clamp")));
    let mut out: Vec<String> = vec![];
    for r in d.rows("Electrical/stopping.csv").iter().filter(|r| r.f("braking_resistor_W") > 0.0) {
        for c in drives.iter().filter(|x| x["axis"] == r["axis"]).map(|x| &x["breaker"]) {
            if (if c.contains("-S") { servo } else { step }) && !out.iter().any(|o| o == c) {
                out.push(c.into());
            }
        }
    }
    out
}
