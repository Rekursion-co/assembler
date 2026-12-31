//! Can the steps of the motor cell be done with its tools, how long does the set of motors for one line take, and what
//! does it cost? Published values and assumptions are in design/Motors/inputs/process.csv.

use std::collections::BTreeMap;
use std::f64::consts::PI;

use super::motorcell::{Cell, process, seconds, timing};
use super::{cost, first_line};
use crate::judge::{Finding, Worst, least, most, round};
use crate::table::{Design, Row, num};

const STEEL: f64 = 7.65e-6; // kg/mm³
const HEAT: f64 = 460.0; // J/kgK of steel
const STRIP: f64 = 62.0; // mm, width of the coil of the cell
const WEB: f64 = 2.0; // mm of steel that stays between two sheets of the strip, design/Motors/src/program.py

/// One kind of motor core.
struct Core {
    name: String,
    half: f64,
    stack: f64,
    bore: f64,
    rotor: f64,
    slots: f64,
    bottom: f64,
    lip: f64,
    tooth: f64,
    round: bool,
    teeth: (f64, f64, f64), // small teeth on the stator, on the rotor, and the length of one side
    turns: f64,             // that the needle lays
    wire: f64,
    seat: (f64, f64), // of a bearing: outside and width
    gap: f64,         // air between rotor and stator, at the corners of flat magnets
    cups: (f64, f64), // of the rotor: how many, and the height of one. Between them lie the magnets
    row: Row,
}

fn cores(d: &Design) -> Vec<Core> {
    let mut out = vec![];
    for r in d.rows("Motors/inputs/step_motors.csv").iter() {
        let f = |n: &str| r.f(n);
        let bore = f("rotor") + f("gap");
        out.push(Core {
            name: r["motor"].into(),
            half: f("half"),
            stack: f("units") * (2.0 * f("cap") + f("apart")),
            bore,
            rotor: f("rotor"),
            slots: 8.0,
            bottom: f("half") - f("yoke"),
            lip: bore + f("deep") + f("shoe"),
            tooth: f("pole"),
            round: false,
            teeth: (8.0 * f("per_pole"), f("pairs"), f("deep")),
            turns: 8.0 * f("turns"),
            wire: f("wire"),
            seat: (if &r["bearing"] == "608ZZ" { 22.0 } else { 16.0 }, f("bearing_wide")),
            gap: f("gap"),
            cups: (2.0 * f("units"), f("cap")),
            row: r.clone(),
        });
    }
    for r in d.rows("Motors/inputs/magnet_motors.csv").iter() {
        let f = |n: &str| r.f(n);
        out.push(Core {
            name: r["motor"].into(),
            half: f("half"),
            stack: f("stack"),
            bore: f("bore"),
            rotor: f("flat") - f("magnet"),
            slots: f("slots"),
            bottom: f("half") - f("yoke"),
            lip: f("bore") + f("tip"),
            tooth: f("tooth"),
            round: true,
            teeth: (0.0, 0.0, 0.0),
            turns: f("slots") * f("turns"),
            wire: f("wire"),
            seat: (f("shaft") * 1.9, 4.0),
            gap: f("bore") - f("flat").hypot(f("block") / 2.0) - f("band"),
            cups: (1.0, f("stack")),
            row: r.clone(),
        });
    }
    out
}

impl Core {
    /// Lengths of all lines that the laser follows in a sheet of the stator and in one of the rotor, mm: one entry for each stretch between two corners.
    fn lines(&self) -> [Vec<f64>; 2] {
        let ring = |r: f64| vec![2.0 * PI * r / 8.0; 8];
        let mut all = if self.round { ring(self.half) } else { vec![2.0 * self.half; 4] };
        let mut core = ring(self.row.f("shaft") / 2.0);
        // slots: two sides, the bottom and the two inner edges
        let arc = |r: f64| 2.0 * PI * r / self.slots - self.tooth;
        for _ in 0..self.slots as usize {
            let side = self.bottom - self.lip;
            all.extend([side, side, arc(self.bottom), arc(self.lip) / 3.0, arc(self.lip) / 3.0]);
            all.extend([self.lip - self.bore; 2]);
        }
        // the faces of the poles: smooth, or with small teeth
        let (a, b, deep) = self.teeth;
        if a > 0.0 {
            let wide = 2.0 * PI * self.bore / self.row.f("pairs") / 2.0;
            all.extend(vec![wide; (2.0 * a) as usize]);
            all.extend(vec![deep; (2.0 * a) as usize]);
            core.extend(vec![wide; (2.0 * b) as usize]);
            core.extend(vec![deep; (2.0 * b) as usize]);
        } else {
            all.extend(vec![2.0 * PI * self.bore / self.slots * 0.8; self.slots as usize]);
            let sides = self.row.f("poles") * self.row.f("split");
            core.extend(vec![2.0 * self.rotor * (PI / sides).tan(); sides as usize]);
        }
        all.extend(vec![2.5; 16]); // four screw holes
        [all, core]
    }

    fn sheets(&self, sheet: f64) -> f64 {
        (self.stack * 0.96 / sheet).round()
    }

    /// Sheets of the rotor, counted like design/Control/jobs.py: a cup is full when one sheet more would miss its height by more than half a sheet.
    fn rotor_sheets(&self, sheet: f64) -> f64 {
        let (cups, high) = self.cups;
        if cups < 2.0 {
            return self.sheets(sheet);
        }
        let one = sheet / 0.96;
        (((high / one - 0.5).floor() + 1.0).max(1.0) * cups).min(self.sheets(sheet))
    }

    /// Length of strip for one motor, mm. After each sheet of the stator comes one of the rotor, until the rotor has all of its own.
    fn strip(&self, sheet: f64) -> f64 {
        let (all, core) = (self.sheets(sheet), self.rotor_sheets(sheet));
        let wide = if self.row.has("flat") { self.row.f("flat") } else { self.rotor }; // the core of flat magnets is smaller
        core * 2.0 * (self.half + wide + WEB) + (all - core) * (2.0 * self.half + WEB)
    }

    /// Area of the stator and of the rotor in the press, mm².
    fn area(&self) -> [f64; 2] {
        let slot = PI * (self.bottom.powi(2) - self.lip.powi(2)) / self.slots - self.tooth * (self.bottom - self.lip);
        let outside = if self.round { PI * self.half.powi(2) } else { (2.0 * self.half).powi(2) * 0.97 };
        [
            outside - PI * self.bore.powi(2) - self.slots * slot,
            PI * self.rotor.powi(2) - PI * (self.row.f("shaft") / 2.0).powi(2),
        ]
    }
}

/// Steel in mm³ that one motor of each kind leaves in the scrap drawer: its strip less its sheets, and the bad motors.
pub fn waste(d: &Design) -> Vec<(String, f64)> {
    let p = |n: &str| process(d, n);
    (cores(d).iter())
        .map(|c| {
            let t = p("sheet");
            let [stator, rotor] = c.area();
            let kept = stator * c.sheets(t) + rotor * c.rotor_sheets(t);
            (c.name.clone(), (STRIP * c.strip(t) - kept) * t * (1.0 + p("scrap")))
        })
        .collect()
}

/// Seconds until the middle of a stack between two hot plates is at the bonding temperature.
fn through(d: &Design, stack: f64) -> f64 {
    let p = |n: &str| process(d, n);
    let half = stack / 2.0 * 1e-3;
    let flow = p("through_W_mK") / (STEEL * 1e9 * HEAT);
    let left = (p("plate_C") - p("bond_C")) / (p("plate_C") - 25.0);
    half * half / flow * 4.0 / (PI * PI) * (4.0 / PI / left).ln()
}

/// The core and the row of moves of a made motor: M36P is an M36, an actuator A15 has an M15.
fn core_of<'a>(all: &'a [Core], made: &str) -> &'a Core {
    let name = made.replace("A15", "M15");
    let exact = all.iter().find(|c| c.name == name);
    let start = || all.iter().find(|c| name.len() == c.name.len() + 1 && name.starts_with(&c.name));
    exact.or_else(start).unwrap_or_else(|| panic!("no core for {made}"))
}

/// °C of a stator on its block of aluminium, as long after the oven as a hand may come near it, and when the wheel comes. Its heat goes through
/// still air and epoxy into the block, and into the air: rising air, and radiation. The sixth in a row counts, so the block is warm already.
fn cooled(d: &Design, c: &Core, kg: f64, times: [f64; 2]) -> [f64; 2] {
    let p = |n: &str| process(d, n);
    let (air, half, high, bore) = (p("cell_C"), c.half * 1e-3, c.stack * 1e-3, c.bore * 1e-3);
    let face = if c.round { PI * half * half } else { 4.0 * 0.97 * half * half };
    let side = if c.round { 2.0 * PI * half * high } else { 8.0 * half * high };
    let skin = side + 0.6 * (face - PI * bore * bore) + PI * bore * high;
    let [x, y, z] = ["block_x", "block_y", "block_z"].map(|n| p(n) * 1e-3);
    let block = 2700.0 * 900.0 * x * y * z; // J/K
    let bare = 2.0 * (x + y) * z + x * y - face;
    let down =
        kg / (7650.0 * 0.96 * high) / (p("under_mm") * 1e-3 / 0.028 + 0.15e-3 / 0.25 + high / 3.0 / p("through_W_mK"));
    let film = |over: f64, high: f64, skin: f64| {
        let (a, b) = (air + 273.15, air + 273.15 + over);
        1.42 * (over.max(0.01) / high).powf(0.25) + skin * 5.67e-8 * (a * a + b * b) * (a + b)
    };
    let (mut below, mut out) = (0.0f64, [0.0; 2]); // both over the air
    for _ in 0..6 {
        let mut warm = p("bond_C") - air;
        for t in 0..times[1] as usize {
            if t == times[0] as usize {
                out[0] = air + warm;
            }
            let into = down * (warm - below);
            warm -= (into + film(warm, high, p("skin_e")) * skin * warm) / (kg * 490.0);
            below += (into - (film(below, z, 0.3) * bare + p("shelf_W_K")) * below) / block;
        }
        out[1] = air + warm;
    }
    out
}

/// Seconds that the program keeps everybody away from the stator of this core on its block, and seconds until the wheel may come.
fn cooling(d: &Design, c: &Core) -> [f64; 2] {
    let list = d.rows("Motors/data/cooling.csv");
    let row = list.iter().find(|r| r["motor"] == *c.name).unwrap_or_else(|| panic!("how long does {} cool?", c.name));
    ["hot_s", "seconds"].map(|n| row.f(n))
}

/// Mass of the stator before it is wound.
fn stator_kg(d: &Design, c: &Core) -> f64 {
    (d.rows("Motors/data/pieces.csv").iter())
        .filter(|r| r["motor"].trim_end_matches('B') == c.name && &r["piece"] == "stator")
        .map(|r| r.f("kg"))
        .fold(0.0, f64::max)
}

/// The list of moves for this core. One with a brake stands for both.
fn program_of(d: &Design, c: &Core) -> String {
    let moves = d.rows("Motors/data/moves.csv");
    [format!("{}B", c.name), c.name.clone()]
        .into_iter()
        .find(|n| moves.iter().any(|r| &r["motor"] == n))
        .unwrap_or_else(|| panic!("nobody wrote the moves of {}", c.name))
}

/// Seconds at each station for one motor.
#[derive(Clone, Default, Debug)]
struct Work {
    cut: f64,
    press: [f64; 2],
    coat: f64,
    block: f64, // here it cools
    hot: f64,   // so long nobody may reach in
    grind: [f64; 2],
    wind: f64,
    join: f64,
    test: f64,
    hand: f64,    // one way of the hand
    joined: bool, // by the cell. The others get their rotor from a person on the bench
}

fn work(d: &Design, cell: &Cell, c: &Core) -> Work {
    let p = |n: &str| process(d, n);
    let program = program_of(d, c);
    let (t, moves) = (timing(cell, d, &program), d.rows("Motors/data/moves.csv"));
    let of = |n: &str| t.get(n).copied().unwrap_or(0.0);
    let count = |fits: &dyn Fn(&Row) -> bool| moves.iter().filter(|r| r["motor"] == *program && fits(r)).count();
    // A person puts a small motor together on the bench. Its test is a list of its own
    let bench = timing(cell, d, &format!("test {}", c.name)).get("test").copied().unwrap_or(0.0);
    let axis = |n: &str| cell.pace(n);
    let (v, a) = axis("Cut Y");
    let v = v.min(speed_of_laser(d));
    // the list shows one sheet for each pile: stator, rotor, and the next cup of the rotor
    let each = of("cut") / count(&|r| &r["what"] == "strip moves on") as f64 + 4.0 * p("pierce_s");
    let [all, core] = c.lines().map(|q| q.iter().map(|l| seconds(*l, v, a)).sum::<f64>() + each);
    let grind = |r: f64| 2.0 * PI * r * c.stack * p("grind_stock") / p("grind_mm3_s");
    let head = d
        .rows("Motors/data/pieces.csv")
        .iter()
        .filter(|r| r["motor"] == *program && &r["piece"] == "wound")
        .map(|r| r.f("head"))
        .sum::<f64>();
    let ((zv, za), (cv, ca)) = (axis("Wind Z"), axis("Wind C"));
    // each turn: twice through a slot, twice round the end of the tooth
    let turn = 2.0 * seconds(c.stack + 2.0 * head + 4.0, zv, za) + 2.0 * seconds(360.0 / c.slots, cv, ca);
    let visits = count(&|r| &r["act"] == "take" || &r["act"] == "put");
    Work {
        cut: c.sheets(p("sheet")) * all
            + c.rotor_sheets(p("sheet")) * core
            + (c.sheets(p("sheet")) + c.rotor_sheets(p("sheet"))) * p("sheet_wait_s"),
        press: [0, 1].map(|_| through(d, c.stack) + p("bond_hold_s") + of("press") / 2.0),
        coat: p("dip_s") + p("cure_s") + of("coat") + of("strip"),
        block: cooling(d, c)[1],
        hot: cooling(d, c)[0],
        grind: [p("grind_hand_s") + grind(c.bore) + of("grind"), grind(c.rotor) + of("grind")],
        wind: c.turns * turn + c.slots * 6.0 + of("wind"),
        join: of("join") + p("glue_s"),
        test: p("test_s") + of("test") + bench,
        hand: of("runner") / visits as f64 * 2.0,
        joined: count(&|r| &r["what"] == "driver over a screw") > 0,
    }
}

/// mm/s that the power of the laser allows.
fn speed_of_laser(d: &Design) -> f64 {
    let p = |n: &str| process(d, n);
    p("laser_W") / (p("cut_energy") * p("sheet") * p("kerf"))
}

/// Who has to do something before a step begins.
#[derive(Clone, Copy, PartialEq)]
enum Who {
    Nobody,
    Inside, // a person opens the cell
    Port,   // a person clears the port, and the cell works on
}
use Who::{Inside, Nobody, Port};

/// What is done for one motor: from which station the piece comes, where it goes, what has to be over before, what has to have begun, who.
type Step = (usize, usize, &'static [usize], &'static [usize], Who);
const STEPS: [Step; 19] = [
    (NONE, NONE, &[], &[], Inside),   // 0 needle, wheels, rings and strip of a new kind
    (NONE, 0, &[0], &[], Nobody),     // 1 the cutter makes both stacks
    (0, 0, &[1], &[], Inside),        // 2 foils go between the cups of the rotor
    (0, 1, &[2], &[], Nobody),        // 3 the press bonds the stator
    (1, 2, &[3], &[], Nobody),        // 4 powder and oven
    (2, 3, &[4], &[], Nobody),        // 5 it cools on the block
    (3, 4, &[5], &[], Nobody),        // 6 to the grinding table
    (4, 4, &[6], &[], Inside),        // 7 a person scrapes the rims, then the wheel
    (4, 5, &[7], &[], Inside),        // 8 a person takes the claws off, then the needle winds
    (NONE, 4, &[8], &[], Nobody),     // 9 the wheel goes round the rotor
    (0, 1, &[2], &[4], Nobody),       // 10 the press bonds the rotor
    (1, PORT, &[10], &[], Nobody),    // 11 the hand brings it to the port
    (PORT, NONE, &[11], &[], Port),   // 12 a person takes it and lays the cap there
    (5, 6, &[8, 12], &[], Nobody),    // 13 to the joining press
    (6, 6, &[13, 9], &[], Inside),    // 14 a person puts the rotor in, then the press
    (6, 7, &[14], &[], Inside),       // 15 a person moves the motor to the test
    (7, NONE, &[15], &[], Inside),    // 16 a person takes it out
    (5, PORT, &[8, 11], &[], Nobody), // 17 a small stator goes to the port
    (PORT, NONE, &[17], &[], Port),   // 18 a person takes it
];
const JOINED: [usize; 17] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16];
const SMALL: [usize; 13] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 17, 18]; // a person puts these together
const BY_HAND: [usize; 9] = [3, 4, 5, 6, 10, 11, 12, 13, 17]; // the hand of the cell carries the piece
const PORT: usize = 8;
const NONE: usize = 9; // no station
const NEVER: f64 = f64::INFINITY;

/// How the set is played.
#[derive(Clone, Copy)]
struct Way {
    there: f64, // so many hours of the day somebody comes when the cell asks. The hours for refilling are part of them, and the play leaves those out
    together: bool, // one coming for everything that waits. Before 2027 the cell asked for each step alone
    first: bool, // the first set of a cell: no rotor is in hand yet
}

/// One set of motors, played.
#[derive(Default, Debug)]
struct Set {
    days: f64,
    share: Vec<(&'static str, f64)>, // of the time in which each station has a piece
    good: f64,
    visits: f64,  // of a person, for one day
    minutes: f64, // of one visit, with the short waits in it
    steps: f64,   // things to do in one visit
}

/// Plays the whole set through the stations as the control program does it, design/Control/shop.py and cells.py. A station stays taken until the hand has fetched the piece.
/// Before a person may reach in, all work in the cell ends: only the cutter between two sheets and a stator that is no longer hot may wait. The cell asks when nothing else can go on, and then for everything that waits.
/// The first set begins with one rotor of each kind that the cell joins, and with the small motors: the glue of these rotors needs a day. Later sets begin with the rotors that the one before has left.
fn set(d: &Design, all: &[Core], works: &BTreeMap<String, Work>, way: Way) -> Set {
    const NAMES: [&str; 9] = ["cut", "press", "coat", "block", "grind", "wind", "join", "test", "port"];
    let p = |n: &str| process(d, n);
    let mut jobs: Vec<(&str, &str)> = vec![]; // core and kind
    let list = d.rows("Motors/inputs/replaces.csv");
    for r in list.iter() {
        jobs.extend(vec![(core_of(all, &r["made"]).name.as_str(), &r["made"]); r.f("pieces") as usize]);
    }
    let kinds: Vec<(&str, &str)> = jobs.iter().fold(vec![], |mut v, j| {
        if !v.contains(j) {
            v.push(*j);
        }
        v
    });
    let nth = |j: &(&str, &str)| {
        let core = kinds.iter().position(|q| q.0 == j.0);
        (works[j.0].joined, core, kinds.iter().position(|q| q == j))
    };
    jobs.sort_by_key(nth);
    let good = jobs.len() as f64;
    let more = (good * p("scrap")).ceil() as usize;
    jobs.extend(jobs.clone().iter().step_by((good as usize / more).max(1)).take(more));
    jobs.sort_by_key(nth);
    let day = p("hours_a_day") * 3600.0;
    let awake = day - (24.0 - way.there) * 3600.0;
    let (door, task, at_once) = (p("door_s"), p("visit_s") - p("door_s"), p("at_once") as usize);
    let cups = |k: usize| core_of(all, jobs[k].1).cups.0;
    let who = |k: usize, o: usize| match o {
        0 if k > 0 && jobs[k] == jobs[k - 1] => Nobody,
        2 if cups(k) < 2.0 => Nobody,
        _ => STEPS[o].4,
    };
    let does = |o: usize| match o {
        0 => p("new_kind_s"),
        7 => p("grind_hand_s"),
        12 | 16 | 18 => p("port_s"),
        _ => task,
    };
    let takes = |k: usize, o: usize| {
        let w = &works[jobs[k].0];
        match o {
            1 => w.cut,
            3 => w.press[0],
            4 => w.coat,
            5 => w.block,
            7 => w.grind[0] - p("grind_hand_s"),
            8 => w.wind,
            9 => w.grind[1],
            10 => w.press[1],
            14 => w.join,
            15 => w.test,
            _ => 0.0,
        }
    };
    let of = |k: usize| if works[jobs[k].0].joined { &JOINED[..] } else { &SMALL[..] };
    let mut end = vec![[NEVER; 19]; jobs.len()]; // when each step of each motor is over
    let mut on: [Option<usize>; 10] = [None; 10]; // whose piece lies on each station
    let (mut busy, mut since) = ([0.0f64; 10], [0.0f64; 10]);
    let (mut t, mut hand, mut stands, mut low, mut dry) = (0.0f64, 0.0f64, 0.0f64, 0usize, 0.0f64);
    if way.first {
        // one rotor of each kind: the press works on one while the cutter makes the next
        t = kinds
            .iter()
            .filter(|j| works[j.0].joined)
            .map(|j| {
                let w = &works[j.0];
                (w.cut / 2.0).max(w.press[1] + 2.0 * w.hand + p("visit_s"))
            })
            .sum();
        dry = t + p("rotor_glue_h") / 24.0 * day;
    }
    let (mut came, mut last): (Option<f64>, f64) = (None, 0.0); // a person is here since then, and did something until then
    let (mut visits, mut inside, mut steps) = (0.0f64, 0.0f64, 0.0f64);
    while low < jobs.len() {
        let now = low..jobs.len().min(low + at_once);
        let rests = |k: usize, o: usize, e: f64| o == 1 || o == 5 && t >= e - takes(k, 5) + works[jobs[k].0].hot;
        let may = |k: usize, o: usize, end: &Vec<[f64; 19]>, on: &[Option<usize>; 10]| {
            let (_, to, over, begun, _) = STEPS[o];
            let (e, w) = (&end[k], &works[jobs[k].0]);
            if e[o] < NEVER || over.iter().any(|x| e[*x] > t) || begun.iter().any(|x| e[*x] == NEVER) {
                return false;
            }
            if o == 0 {
                return k == low || jobs[k] == jobs[k - 1] && end[k - 1][1] < NEVER;
            }
            if o == 14 && dry > t || to != NONE && on[to].is_some_and(|j| j != k) || o == 6 && on[4].is_some() {
                return false;
            }
            if k == 0 {
                return true;
            }
            // the motor before goes first, and its rotor leaves the cutter before new sheets come
            let (was, b) = (&works[jobs[k - 1].0], &end[k - 1]);
            if of(k - 1).contains(&o) && b[o] == NEVER || [1, 3].contains(&o) && b[10] == NEVER {
                return false;
            }
            // no stack waits hot: it goes into the press when the oven and the block will be free for it
            let coated = if b[4] < NEVER { b[4] } else { t + was.coat };
            let left = if b[5] < NEVER { b[5] - t } else { (coated - t).max(0.0) + was.block };
            o != 3 || left <= w.press[0] + w.coat + 2.0 * w.hand
        };
        let mut go =
            |k: usize, o: usize, at: f64, end: &mut Vec<[f64; 19]>, on: &mut [Option<usize>; 10], hand: &mut f64| {
                let (from, to, ..) = STEPS[o];
                let mut leaves = |s: usize| {
                    if on[s].take().is_some() {
                        busy[s] += at - since[s];
                    }
                };
                if from != to && from != NONE && o != 3 {
                    leaves(from); // the stator leaves the rotor in the cutter
                }
                if o == 14 {
                    leaves(4); // the person takes the ground rotor along
                }
                if to != NONE && on[to] != Some(k) {
                    (on[to], since[to]) = (Some(k), at);
                }
                let mut begins = at;
                if BY_HAND.contains(&o) {
                    *hand = hand.max(at) + works[jobs[k].0].hand;
                    begins = *hand;
                }
                end[k][o] = begins + takes(k, o);
            };
        if t >= stands {
            let mut moved = false;
            for (k, o) in now.clone().flat_map(|k| of(k).iter().map(move |o| (k, *o))) {
                let free = t >= hand || !BY_HAND.contains(&o);
                if free && who(k, o) == Nobody && may(k, o, &end, &on) {
                    go(k, o, t, &mut end, &mut on, &mut hand);
                    moved = true;
                }
            }
            if moved {
                continue;
            }
            let ask = |w: Who| -> Vec<(usize, usize)> {
                let list = now.clone().flat_map(|k| of(k).iter().map(move |o| (k, *o)));
                list.filter(|&(k, o)| who(k, o) == w && may(k, o, &end, &on)).collect()
            };
            let (doors, port) = (ask(Inside), ask(Port));
            let run: Vec<(usize, usize, f64)> = now
                .clone()
                .flat_map(|k| (0..19).map(move |o| (k, o)))
                .map(|(k, o)| (k, o, end[k][o]))
                .filter(|q| q.2 > t && q.2 < NEVER)
                .collect();
            let quiet = t >= hand && run.iter().all(|&(k, o, e)| rests(k, o, e));
            let comes = t % day < awake;
            let waits = !doors.is_empty() || !port.is_empty();
            let at_port = !port.is_empty() && (came.is_some() && t >= hand || !way.together && doors.is_empty());
            if comes && waits && (quiet || at_port) {
                came.get_or_insert(t);
                let mut over = t;
                let mut takes_up = if quiet { doors.clone() } else { vec![] };
                if !way.together {
                    takes_up.truncate(1);
                }
                if takes_up.is_empty() {
                    takes_up.push(port[0]);
                } else {
                    over += door;
                }
                steps += takes_up.len() as f64;
                over += takes_up.iter().map(|q| does(q.1)).sum::<f64>();
                if who(takes_up[0].0, takes_up[0].1) == Inside {
                    stands = over;
                    for j in now.clone() {
                        if end[j][1] > t && end[j][1] < NEVER {
                            end[j][1] += over - t; // the cutter rests
                        }
                    }
                }
                for (k, o) in takes_up {
                    go(k, o, over, &mut end, &mut on, &mut hand);
                }
                (t, last) = (over, over);
                continue;
            }
            if let Some(since) = came {
                // the person goes when the next thing is more than some minutes away
                let next = |k: usize, o: usize| of(k).iter().any(|x| who(k, *x) != Nobody && STEPS[*x].2.contains(&o));
                let soon = run.iter().filter(|q| next(q.0, q.1)).map(|q| q.2 - t).fold(NEVER, f64::min);
                let work = run.iter().filter(|q| !rests(q.0, q.1, q.2)).map(|q| q.2 - t);
                let stay = p("stay_s");
                let all_long = work.clone().fold(NEVER, f64::min) > stay && work.clone().count() > 0;
                if !comes || !waits && soon > stay || waits && (work.clone().any(|x| x > stay) || !quiet && all_long) {
                    (visits, inside, came) = (visits + 1.0, inside + last - since, None);
                }
            }
        }
        let was = low;
        while low < jobs.len() && end[low][*of(low).last().unwrap()] <= t {
            low += 1;
        }
        if low == was {
            t += 20.0;
        }
    }
    let share = NAMES.iter().zip(busy).map(|(n, b)| (*n, b / t)).collect();
    let (days, each) = (t / day, visits.max(1.0));
    Set { days, share, good, visits: visits / days, minutes: inside / 60.0 / each, steps: steps / each }
}

pub fn run(d: &Design) -> Vec<Finding> {
    let p = |n: &str| process(d, n);
    let cell = Cell::read(d);
    let all = cores(d);
    let works: BTreeMap<String, Work> = all.iter().map(|c| (c.name.clone(), work(d, &cell, c))).collect();
    let mut out = tools(d, &cell, &all);
    out.extend(heat(d, &all, &works));
    out.extend(winding(d, &all));
    let always = Way { there: 24.0, together: true, first: false };
    let Set { days, share, good, visits, minutes, steps } = set(d, &all, &works, always);
    let alone = set(d, &all, &works, Way { together: false, ..always });
    let first = set(d, &all, &works, Way { first: true, ..always }).days;
    let shift = |there| set(d, &all, &works, Way { there, ..always });
    let (two, one) = (shift(16.0), shift(8.0));
    let text: Vec<String> = share.iter().map(|(n, s)| format!("{n} {:.0} %", s * 100.0)).collect();
    out.push(
        most(
            "motormaking.set_days",
            "Days to make all motors of one line, with scrap",
            round(days, 1),
            "days",
            p("days_goal"),
        )
        .worst(format!(
            "{good:.0} motors. Time in use: {}. A person comes {visits:.0} times a day for {minutes:.0} minutes and does {steps:.1} things each time. If the cell asked for each thing alone it would be {:.0} times and {:.1} days. The first set takes {first:.1} days with a rotor of each kind made before all others. With somebody there for 16 hours a day a later set takes {:.1} days, for 8 hours {:.1}",
            text.join(", "),
            alone.visits,
            alone.days,
            two.days,
            one.days
        ))
        .basis("computed cutting, heating, cooling, grinding and winding times, moves of data/moves.csv, every stop for a person, waits of one sheet read in the simulated cell")
        .note("Nobody has timed a real step. The count assumes that somebody comes at once, day and night"),
    );
    out.extend(price(d, &all));
    out
}

/// Laser, press, grinder, joining press, air.
fn tools(d: &Design, cell: &Cell, all: &[Core]) -> Vec<Finding> {
    let p = |n: &str| process(d, n);
    let mut bond = Worst::least();
    for c in all {
        for (a, what) in c.area().into_iter().zip(["stator", "rotor"]) {
            bond.see(p("press_N") / a, format!("{} {what}, {a:.0} mm²", c.name));
        }
    }
    // the press pushes beside its rails: two blocks on each of two rails carry the moment
    let press = d.rows("Motors/data/parts.csv");
    let blocks: Vec<&Row> = press.iter().filter(|r| r["name"].starts_with("Press Z block")).collect();
    let mid = |name: &str, axis: usize| cell.middle(name)[axis];
    let arm = (mid("Upper hot plate", 1) - mid("Press Z block", 1)).abs();
    let tall: Vec<f64> = blocks.iter().map(|b| mid(&b["name"], 2)).collect();
    let apart =
        tall.iter().fold(f64::NEG_INFINITY, |a, b| a.max(*b)) - tall.iter().fold(f64::INFINITY, |a, b| a.min(*b));
    let each = p("press_N") * arm / apart / 2.0;
    // the deck between column and foot bends
    let deck = p("press_N") * arm / (190.0 * 12f64.powi(2) / 6.0);
    // a bearing seat with 8 µm of interference: ring in an aluminium cap of 1.7 times its diameter
    let mut fit = Worst::most();
    for c in all {
        let (e_al, e_st) = (70e3, 210e3);
        let k = 1.7f64;
        let (outer, wide) = c.seat;
        let soft = outer * ((k * k + 1.0) / (k * k - 1.0) + 0.33) / e_al + outer * ((1.0 + 0.6) / (1.0 - 0.6)) / e_st;
        fit.see(0.15 * PI * outer * wide * 0.008 / soft, &c.name);
    }
    // the wheel takes its power from an M36 with a belt
    let own = d.rows("Motors/data/motors.csv");
    let m36 = own.iter().find(|r| &r["motor"] == "M36").expect("an M36");
    let curve: Vec<(f64, f64)> = m36["curve_unlucky"]
        .split_whitespace()
        .filter_map(|q| q.split_once(':'))
        .map(|(n, t)| (num(n), num(t)))
        .collect();
    let watt = crate::physics::motors::falling(8000.0, &curve) * 8000.0 * PI / 30.0 * 0.9;
    // air through a nozzle at the speed of sound
    let hole = PI / 4.0 * (p("nozzle") * 1e-3).powi(2);
    let bar = (p("air_bar") + 1.0) * 1e5;
    let flow = 0.0404 * bar * hole * 0.9 / 293f64.sqrt() / 1.2; // m³/s of free air
    let work = 1e5 * (p("air_bar") + 1.0).ln() / 0.35; // J for each m³ of free air
    let mist = flow * (p("mist_mm") / p("nozzle")).powi(2) * (p("mist_bar") + 1.0) / (p("air_bar") + 1.0);
    let change = p("release_l") * 1e-3 / p("release_s");
    let mill = mist + change + p("seal_l_min") / 60e3;
    let pump = work * (flow * p("air_use") + mill);
    let m60 = own.iter().find(|r| &r["motor"] == "M60").expect("an M60");
    // for good a servo gives the torque of its rated current, 70 % of the short-time current
    let gives =
        num(m60["curve_unlucky"].split(':').nth(1).unwrap().split(' ').next().unwrap()) * 0.7 * 2500.0 * PI / 30.0;
    vec![
        least(
            "motormaking.cut_power",
            "Cutting speed that the laser allows over the speed of the axes",
            speed_of_laser(d) / cell.pace("Cut Y").0,
            "x",
            1.3,
        )
        .basis("65 J for each mm³ of kerf, from 1,200 W at 20 m/min in 0.5 mm sheet, doi 10.3390/ma16041642")
        .note("The study cut with nitrogen. Whether air leaves a clean edge at 0.35 mm needs a trial"),
        least(
            "motormaking.bond_pressure",
            "Pressure on the largest stack in the press",
            bond.value(),
            "N/mm²",
            p("bond_low"),
        )
        .worst(bond.at)
        .basis("150 to 300 N/cm², thyssenkrupp stabolit 70"),
        least("motormaking.press_rails", "Static safety of the slide blocks of the press", 5880.0 / each, "x", 1.5)
            .worst(format!("{each:.0} N on a block, {arm:.0} mm beside the rails"))
            .basis("static load of an MGN12H block 5.88 kN, maker's table"),
        most("motormaking.press_deck", "Bending stress in the deck below the press", deck, "MPa", 120.0)
            .basis("plate of 190 x 12 mm that carries the whole moment, half of the yield strength of EN AW-6082"),
        most("motormaking.bearing_fit", "Force that presses a bearing into its cap", fit.value(), "N", p("bearing_N"))
            .worst(fit.at)
            .basis("8 µm of interference, friction 0.15, thick-walled rings"),
        least(
            "motormaking.grind_power",
            "Power at the grinding wheel over the need",
            watt / (p("grind_mm3_s") * p("grind_J_mm3")),
            "x",
            1.5,
        )
        .basis("40 J for each mm³ of steel, unlucky M36 at 8,000 rpm"),
        least(
            "motormaking.air",
            "Power of the air pump motor over the need of motor cell and mill cell",
            gives / pump,
            "x",
            1.2,
        )
        .worst(format!(
            "{:.0} l/min of free air for the laser, {:.0} for the mill cell, {pump:.0} W",
            flow * 60e3 * p("air_use"),
            mill * 60e3
        ))
        .basis("sonic flow through both nozzles, pump with 35 % efficiency")
        .note("The oil mist never stops here. Its unit has to be measured, trial P33"),
        least(
            "motormaking.air_low",
            "Lowest pressure in the air tank while both cells take all they can, over that of a tool change",
            low_air(d, flow, mist, gives) / p("release_bar"),
            "x",
            1.1,
        )
        .basis("four hours in steps of 0.05 s: laser cuts without a pause, mist on, a tool change each minute")
        .note("The pump needs less power for each litre at a lower pressure, so the tank finds a level by itself"),
        least(
            "motormaking.focus",
            "Error of the height that the focus of the laser allows over the one that it has",
            focus(d),
            "x",
            1.5,
        )
        .basis("Gaussian beam with the beam quality of the maker, no wider than the kerf at both faces of the sheet"),
    ]
}

/// Lowest pressure over the atmosphere in bar. flow and mist in m³ of free air a second, gives in W at the pump.
fn low_air(d: &Design, flow: f64, mist: f64, gives: f64) -> f64 {
    // read once: every look into a table with a planted fault builds it again
    let [tank, on, full, seal, change, pause] =
        ["tank_l", "pump_on_bar", "air_bar", "seal_l_min", "release_l", "release_s"].map(|n| process(d, n));
    let (step, tank) = (0.05, tank * 1e-3);
    let (mut bar, mut low, mut runs) = (on, f64::INFINITY, true);
    for i in 0..(4.0 * 3600.0 / step) as usize {
        if bar < on {
            runs = true;
        } else if bar > full {
            runs = false;
        }
        let into = if runs { gives * 0.35 / (1e5 * (bar + 1.0).ln()) } else { 0.0 };
        let mut out = flow * (bar + 1.0) / (full + 1.0) + mist + seal / 60e3;
        if (i as f64 * step) % pause < 0.5 {
            out += change * 1e-3 / 0.5;
        }
        bar = (bar + (into - out) * step / tank).max(0.0);
        low = low.min(bar);
    }
    low
}

/// How far the sheet may be from the focus until the beam at its far face is as wide as the kerf, over the error of the height.
fn focus(d: &Design) -> f64 {
    let p = |n: &str| process(d, n);
    let spot = p("laser_core") * p("lens_out") / p("lens_in");
    let long = PI * (spot / 2.0).powi(2) / (p("laser_m2") * p("laser_nm") * 1e-6); // Rayleigh length in mm
    let wide = p("kerf") / spot;
    if wide <= 1.0 {
        return 0.0;
    }
    (long * (wide * wide - 1.0).sqrt() - p("sheet") / 2.0) / p("height_mm")
}

fn heat(d: &Design, all: &[Core], works: &BTreeMap<String, Work>) -> Vec<Finding> {
    let p = |n: &str| process(d, n);
    let (mut cold, mut slow, mut heater) = (Worst::least(), Worst::most(), Worst::least());
    let (mut warm, mut near) = (Worst::most(), Worst::most());
    for c in all {
        let kg = stator_kg(d, c);
        let rest = cooling(d, c);
        let [hand, wheel] = cooled(d, c, kg, rest);
        near.see(hand, format!("{} after {:.0} minutes", c.name, rest[0] / 60.0));
        warm.see(wheel, format!("{} after {:.0} minutes", c.name, rest[1] / 60.0));
        // from the press over the strip nest to the powder: three ways of the hand
        let skin = (2.0 * PI * (c.half + c.bore) * c.stack + 2.0 * c.area()[0]) * 1e-6;
        let rate = p("cool_W_m2K") * skin / (kg * HEAT);
        let away = 3.0 * works[&c.name].hand;
        cold.see(25.0 + (p("plate_C") - 25.0) * (-rate * away).exp(), format!("{} after {away:.0} s", c.name));
        let t = through(d, c.stack);
        slow.see(t / 60.0, &c.name);
        heater.see(p("press_heater_W") / (kg * HEAT * (p("bond_C") - 25.0) / t), &c.name);
    }
    // the laser hangs on a circuit of its own, which must stand all that the source can take
    let watts = p("laser_mains_W").max(2.0 * p("press_heater_W") * 0.6 + 300.0 + p("others_W"));
    vec![
        least(
            "motormaking.powder_heat",
            "Coldest stack when it reaches the powder",
            cold.value(),
            "°C",
            p("powder_low_C"),
        )
        .worst(cold.at)
        .basis("cooling in still air with 20 W/m²K. The stack leaves the press with the temperature of its plates"),
        most(
            "motormaking.grind_heat",
            "Warmest stator when the wheel comes to its bore",
            warm.value(),
            "°C",
            p("grind_C"),
        )
        .worst(warm.at)
        .basis("0.2 mm of still air between stack and block, rising air and radiation, sixth stator in a row. Air of the cell at 25 °C, time of data/cooling.csv")
        .note("Nobody has measured it. A stator ground at 200 °C has a bore that is 0.01 to 0.04 mm too small when it is cold"),
        most(
            "motormaking.hand_heat",
            "Warmest stator on the block when the cell asks a person in",
            near.value(),
            "°C",
            p("touch_C"),
        )
        .worst(near.at)
        .basis("the same count, after hot_s of data/cooling.csv. Press and oven are hot then too, they have their labels")
        .note("Nobody has measured it"),
        most("motormaking.plates", "Hot plates of the press", p("plate_C"), "°C", 230.0)
            .worst(format!(
                "slowest stack {} is warm through after {:.0} minutes",
                slow.at,
                slow.value().unwrap_or(f64::NAN)
            ))
            .basis("no place of a stack over 230 °C for more than a few minutes, thyssenkrupp stabolit 70"),
        least(
            "motormaking.press_heater",
            "Power of the press heaters over the need of the stack",
            heater.value(),
            "x",
            1.5,
        )
        .worst(heater.at)
        .basis("heat capacity of the steel over the time that the heat needs to get in"),
        most(
            "motormaking.power",
            "Power of the fuller one of the two circuits of the cell",
            watts,
            "W",
            p("supply_W"),
        )
        .basis("the laser at full power on the first, heaters for 60 % of the time, pump and the rest on the second. 16 A at 80 %")
        .note("Heat of the cell in the room is not in the model of the hall yet"),
    ]
}

/// The needle bends under the wire and must still pass between two coils. The rotor must run free.
fn winding(d: &Design, all: &[Core]) -> Vec<Finding> {
    let p = |n: &str| process(d, n);
    let (mut free, mut tight, mut gap) = (Worst::least(), Worst::least(), Worst::least());
    for r in d.rows("Motors/inputs/needles.csv").iter() {
        let c = all.iter().find(|c| c.name == r["motor"]).expect("a needle for a motor");
        let pull = p("wire_N_mm2") * PI / 4.0 * c.wire * c.wire;
        // sideways, where the coils are: the bar and the needle bend like beams that are held at one end
        let sag = |long: f64, stiff: f64, block: f64| pull * long.powi(3) / (3.0 * stiff * block);
        let bar = sag(r.f("bar_long"), 210e3, r.f("bar_thick") * r.f("bar_wide").powi(3) / 12.0);
        let (out, bore) = (r.f("outside"), r.f("inside"));
        let tube = PI / 64.0 * (out.powi(4) - bore.powi(4));
        let needle = sag(c.bottom - c.bore + 1.0, 193e3, tube + r.f("blade") * out.powi(3) / 12.0);
        free.see((c.row.f("side_gap") - out) / 2.0 - bar - needle, format!("{}, bends {:.2} mm", c.name, bar + needle));
        tight.see(r.f("inside") / (c.wire + 0.055), &c.name);
    }
    for c in all {
        // everything that brings the rotor out of the middle, all on the same side
        let off = 0.008 + 0.010 + 0.008 + 0.006;
        gap.see(c.gap - off, format!("{}, gap {:.2} mm", c.name, c.gap));
    }
    vec![
        least(
            "motormaking.needle_free",
            "Room left beside the needle between two full coils",
            free.value(),
            "mm",
            0.05,
        )
        .worst(free.at)
        .basis("wire pulled with 60 N/mm², bar and needle bend like beams"),
        least("motormaking.needle_bore", "Bore of the needle over the wire with varnish", tight.value(), "x", 1.2)
            .worst(tight.at)
            .basis("usual clearance for a hollow needle (assumption)"),
        least(
            "motormaking.rotor_free",
            "Air left between rotor and stator if every error points the same way",
            gap.value(),
            "mm",
            0.01,
        )
        .worst(gap.at)
        .basis("ground bore and rotor 8 µm, cap 10 µm, bearing play 8 µm, shaft 6 µm (assumptions)")
        .note("Trial: measure run-out on the first ten rotors"),
    ]
}

/// Prices before freight and reserve in US$, and masses in kg.
struct Money {
    cell: f64,
    first: f64,  // of the cell: its first motors
    drives: f64, // of the cell: step drives
    material: f64,
    bought: f64, // motors that need not be bought
    steel: f64,
    copper: f64,
}

impl Money {
    /// What a line costs more with the cell. Freight, duty and spares of 10.5 % and the reserve of 20 % go with the parts.
    fn more(&self) -> f64 {
        (self.cell + self.material - self.bought) * super::first_line::CELL
    }
}

/// What a line costs more, with freight and reserve, when the cell stands in it and makes its motors.
pub fn more(d: &Design) -> f64 {
    money(d, &cores(d)).more()
}

fn money(d: &Design, all: &[Core]) -> Money {
    let p = |n: &str| process(d, n);
    let parts = d.rows("Motors/inputs/motor_parts.csv");
    let metal = d.rows("Motors/inputs/material.csv");
    let of =
        |n: &str| metal.iter().find(|r| &r["item"] == n).unwrap_or_else(|| panic!("no price of {n}")).f("usd_per_kg");
    let lines = d.rows("data/cost_lines.csv");
    let (mut material, mut bought, mut steel, mut copper) = (0.0, 0.0, 0.0, 0.0);
    let own = d.rows("Motors/data/motors.csv");
    // the motors of the cells and extractors are in the prices of those
    let own_units = ["mill cell", "lathe cell", "gauge cell", "axis cell", "tray lift", "motor cell", "shop"];
    let replaces = d.rows("Motors/inputs/replaces.csv");
    for r in replaces.iter().filter(|r| !own_units.contains(&&r["kind"])) {
        let (n, c) = (r.f("pieces"), core_of(all, &r["made"]));
        let strip = STRIP * c.strip(p("sheet")) * p("sheet") * STEEL;
        let wire = own.iter().find(|m| m["motor"] == *c.name).map_or(f64::NAN, |m| m.f("copper_g")) * 1.15 / 1000.0;
        let row = parts.iter().find(|q| q["made"] == r["made"]).unwrap_or_else(|| panic!("no parts of {}", &r["made"]));
        let rest: f64 =
            ["bearings", "magnets", "shaft", "caps", "electronics", "brake", "other"].iter().map(|k| row.f(k)).sum();
        let n = n * (1.0 + p("scrap"));
        steel += n * strip;
        copper += n * wire;
        material += n * (strip * of("strip") + wire * of("wire") + rest);
        if let Some(l) = lines.iter().find(|l| !r["price_line"].is_empty() && l["name"] == r["price_line"]) {
            bought += r.f("pieces") * l.f("each_USD");
        }
    }
    // The cell cannot make its own first motors. They are bought at the price of the buying list, and step motors share
    // drives for four axes.
    let starters = d.rows("Motors/inputs/starters.csv");
    let listed =
        |n: &str| lines.iter().find(|l| &l["name"] == n).unwrap_or_else(|| panic!("no price of {n}")).f("each_USD");
    let (mut cell, mut first, mut steps) = (0.0, 0.0, 0.0);
    for r in d.rows("Motors/data/parts.csv").iter() {
        if let Some(q) = starters.iter().find(|q| q["motor"] == r["material"]) {
            first += if q["price_line"].is_empty() { q.f("usd") } else { listed(&q["price_line"]) };
            steps += q.f("drive");
            continue;
        }
        cell += if &r["make"] == "buy" { r.f("usd") } else { 0.0 };
    }
    let (blanks, shops) = super::cost::blanks(d, "Motors");
    cell += blanks + shops;
    let more: f64 = metal.iter().filter(|r| &r["how"] == "cell").map(|r| r.f("usd")).sum();
    let drives = (steps / 4.0_f64).ceil() * listed("CL57E-4A");
    Money { cell: cell + more + first + drives, first, drives, material, bought, steel, copper }
}

/// Price of the material of one set, and of the whole line that makes its motors itself.
fn price(d: &Design, all: &[Core]) -> Vec<Finding> {
    let m = money(d, all);
    let Money { cell, first, drives, material, bought, steel, copper } = m;
    let built = first_line::first(d);
    let line = cost::bought(&built) + more(&built);
    vec![
        most(
            "motormaking.price_set",
            "Material for all motors of one line over the price of the bought ones",
            material / bought,
            "x",
            0.8,
        )
        .worst(format!("US${material:.0} against US${bought:.0}, {steel:.0} kg of strip, {copper:.1} kg of wire"))
        .basis("inputs/material.csv and motor_parts.csv. Bought: data/cost_lines.csv")
        .note("Work of the people is not counted"),
        // price_line has room under its limit, so this one has to notice a cell that gets dearer
        most(
            "motormaking.paid",
            "Lines until the motors that need not be bought have paid for the cell",
            cell / (bought - material),
            "lines",
            1.5,
        )
        .worst(format!("cell US${cell:.0}, motors US${:.0} cheaper for each line", bought - material))
        .basis("the same prices, before freight and reserve on both sides")
        .note("Work of the people is not counted"),
        most(
            "motormaking.price_line",
            "Price of the parts of the first line with the motor cell, own motors and no other cell",
            round(line, 0),
            "USD",
            cost::LIMIT,
        )
        .worst(format!(
            "cell US${cell:.0}, of it US${first:.0} for its first motors and US${drives:.0} for step drives"
        ))
        .basis("data/cost_parts_only.csv, with freight and 20 % reserve on what is added and left out")
        .note("The laser waits for a written answer: finding F109"),
    ]
}

/// For a person: the time of each step.
pub fn show(d: &Design) {
    let cell = Cell::read(d);
    for c in cores(d) {
        let w = work(d, &cell, &c);
        println!(
            "{:5}{:4.0} + {:3.0} sheets  cut {:5.1}  press {:4.1} + {:4.1}  coat {:4.1}  grind {:4.1} + {:4.1}  wind {:5.1}  join {:4.1}  test {:3.1} min, hand {:3.0} s a way",
            c.name,
            c.sheets(process(d, "sheet")),
            c.rotor_sheets(process(d, "sheet")),
            w.cut / 60.0,
            w.press[0] / 60.0,
            w.press[1] / 60.0,
            w.coat / 60.0,
            w.grind[0] / 60.0,
            w.grind[1] / 60.0,
            w.wind / 60.0,
            w.join / 60.0,
            w.test / 60.0,
            w.hand
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_stack_twice_as_thick_needs_four_times_as_long() {
        let d = Design::here();
        assert!((through(&d, 40.0) / through(&d, 20.0) - 4.0).abs() < 1e-9);
    }

    #[test]
    fn the_set_takes_at_least_the_time_of_its_slowest_station() {
        let d = Design::here();
        let (cell, all) = (Cell::read(&d), cores(&d));
        let works: BTreeMap<String, Work> = all.iter().map(|c| (c.name.clone(), work(&d, &cell, c))).collect();
        let always = Way { there: 24.0, together: true, first: false };
        let Set { days, share, visits, steps, .. } = set(&d, &all, &works, always);
        assert!(share.iter().all(|s| s.1 > 0.0 && s.1 <= 1.0), "{share:?}");
        // one coming for several things: fewer comings, and the set does not take longer
        let alone = set(&d, &all, &works, Way { together: false, ..always });
        assert!(steps > 2.0 && visits < 0.75 * alone.visits, "{visits} times a day, each thing alone {alone:?}");
        assert!(days < alone.days, "{days} days, each thing alone {alone:?}");
        let shift = set(&d, &all, &works, Way { there: 8.0, ..always }).days;
        assert!(shift > 2.0 * days, "{shift} days with a person for 8 hours a day, {days} with one always there");
        // the first rotors side by side: their glue sets while the small motors are made, so less than two days
        let more = set(&d, &all, &works, Way { first: true, ..always }).days - days;
        assert!(more > 0.0 && more < 2.0, "{more} days more for the first set");
    }

    #[test]
    fn the_laser_goes_round_the_square_sheet_of_the_42_mm_motor() {
        let all = cores(&Design::here());
        let m = core_of(&all, "M42B");
        let outside: f64 = m.lines()[0][..4].iter().sum();
        assert!((outside - 4.0 * 42.3).abs() < 0.01);
        assert_eq!((m.sheets(0.35), m.rotor_sheets(0.35)), (75.0, 64.0)); // as design/Control/jobs.py counts them
        assert_eq!(core_of(&all, "A15L").name, "M15L");
        assert_eq!(core_of(&all, "M36P").name, "M36");
    }
}
