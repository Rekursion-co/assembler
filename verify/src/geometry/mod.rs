//! Checks of the shape: does anything collide on its way, does every screw fit, is anything fixed that has to move?
//!
//! They read the lists and the recorded motion of the design and nothing of its code. The tools in design/src that place parts have
//! a collision test of their own. So two programs have to agree.

use crate::judge::{Finding, none};
use crate::table::Design;

pub mod bodies;
pub mod build;
pub mod holding;
pub mod joints;
pub mod motion;
pub mod stages;
pub mod sweep;

/// What a check found. No line in bad: it passes.
pub struct Answer {
    pub bad: Vec<String>,
    pub seen: String, // how much was looked at. A check that looked at nothing proves nothing
}

pub struct Check {
    pub id: &'static str, // the same as in evals/registry.csv
    pub question: &'static str,
    pub what: &'static str, // the bad things that it counts
    pub run: fn(&Design) -> Answer,
}

pub const ALL: [Check; 7] = [
    Check {
        id: "sweep",
        question: "Does anything collide during the recorded moves?",
        what: "collisions",
        run: collisions,
    },
    Check {
        id: "stages",
        question: "Do bodies and brackets of the drives collide?",
        what: "collisions",
        run: stages::run,
    },
    Check {
        id: "grip",
        question: "Has every screw the right length and grip?",
        what: "joints with a wrong screw",
        run: joints::grip,
    },
    Check { id: "jointmove", question: "Is anything fixed that has to move?", what: "joints", run: joints::fixed },
    Check { id: "held", question: "Is every part held by something?", what: "loose groups", run: holding::held },
    Check {
        id: "bolts",
        question: "Are bought parts held as their maker says, and do no two holes meet?",
        what: "wrong places",
        run: holding::bolts,
    },
    Check {
        id: "build_order",
        question: "Can every machine be built in the order of its list, with the tool that the list names?",
        what: "wrong rows",
        run: build::run,
    },
];

/// The drawn machines, without the parts whose place a real drive takes. `stages` looks at those.
fn collisions(d: &Design) -> Answer {
    let mut all = bodies::machines(d);
    let gone = bodies::built(d, &all);
    for m in &mut all {
        if let Some(away) = gone.get(&m.name) {
            m.parts.retain(|p| !away.contains(&p.id));
        }
    }
    let (hits, tests) = sweep::run(d, &all);
    let line = |h: &sweep::Hit| {
        format!("{} | {} @{} | {} @{} | {:.2} mm", h.machine, h.a.name, h.a.group, h.b.name, h.b.group, h.deep)
    };
    Answer {
        bad: hits.iter().filter(|h| h.why.is_empty()).map(line).collect(),
        seen: format!(
            "{} machines, {:.1} million box tests, {} expected contacts",
            all.len(),
            tests as f64 / 1e6,
            hits.iter().filter(|h| !h.why.is_empty()).count()
        ),
    }
}

pub fn find(id: &str) -> Option<&'static Check> {
    static KNOWN: [Check; 7] = ALL;
    KNOWN.iter().find(|c| c.id == id)
}

impl Check {
    pub fn finding(&self, a: &Answer) -> Finding {
        none(self.id, self.question, self.what, &a.bad, 3).basis(a.seen.clone())
    }
}
