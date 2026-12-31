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

/// What is done for one motor: from which station the piece comes, where it goes, what has to be over before, what has to have begun.
/// A person does something first where the last word is true. The foils of a rotor without cups need nobody.
type Step = (usize, usize, &'static [usize], &'static [usize], bool);
const STEPS: [Step; 15] = [
    (NONE, 0, &[], &[], false),   // 0 the cutter makes both stacks
    (0, 0, &[0], &[], true),      // 1 foils go between the cups of the rotor
    (0, 1, &[1], &[], false),     // 2 the press bonds the stator
    (1, 2, &[2], &[], false),     // 3 powder and oven
    (2, 3, &[3], &[], false),     // 4 it cools on the block
    (3, 4, &[4], &[], false),     // 5 to the grinding table
    (4, 4, &[5], &[], true),      // 6 a person scrapes the rims, then the wheel
    (0, 1, &[1], &[3], false),    // 7 the press bonds the rotor
    (1, NONE, &[7], &[], false),  // 8 the glue of the rotor holds
    (4, 5, &[6], &[], true),      // 9 a person takes the claws off, then the needle winds
    (NONE, 4, &[8], &[9], false), // 10 the wheel goes round the rotor
    (5, 6, &[9], &[], false),     // 11 to the joining press
    (6, 6, &[11, 10], &[], true), // 12 a person puts the rotor in, then the press
    (6, 7, &[12], &[], true),     // 13 a person moves the motor to the test
    (7, NONE, &[13], &[], true),  // 14 a person takes it out
];
const NONE: usize = 8; // no station
const NEVER: f64 = f64::INFINITY;

/// One set of motors, played.
struct Set {
    days: f64,
    share: Vec<(&'static str, f64)>, // of the time in which each station has a piece
    good: f64,
    visits: f64, // of a person, for one day
}

/// Plays the whole set through the stations as the control program does it, design/Control/shop.py and cells.py. A station stays taken until the hand has fetched the piece.
/// Before a person may reach in, all work in the cell ends: only glue, the cutter between two sheets and a stator that is no longer hot may wait. So nothing new begins while somebody is asked for.
/// first: no rotor is in hand yet. Then the first motor of each kind that the cell joins waits a day until the glue of its rotor holds. Later sets begin with the rotors that the one before has left.
/// there: so many hours of the day somebody comes when the cell asks. The hours for refilling are part of them, and the play leaves those out.
fn set(d: &Design, all: &[Core], works: &BTreeMap<String, Work>, first: bool, there: f64) -> Set {
    const NAMES: [&str; 8] = ["cut", "press", "coat", "block", "grind", "wind", "join", "test"];
    let p = |n: &str| process(d, n);
    let mut jobs: Vec<(&str, &str)> = vec![]; // core and kind
    let list = d.rows("Motors/inputs/replaces.csv");
    for r in list.iter() {
        jobs.extend(vec![(core_of(all, &r["made"]).name.as_str(), &r["made"]); r.f("pieces") as usize]);
    }
    let good = jobs.len() as f64;
    let more = (good * p("scrap")).ceil() as usize;
    jobs.extend(jobs.clone().iter().step_by((good as usize / more).max(1)).take(more));
    let (day, visit, at_once) = (p("hours_a_day") * 3600.0, p("visit_s"), p("at_once") as usize);
    let awake = day - (24.0 - there) * 3600.0;
    let glue = p("rotor_glue_h") / 24.0 * day;
    let mut end = vec![[NEVER; 15]; jobs.len()]; // when each step of each motor is over
    let mut on: [Option<(usize, usize)>; 9] = [None; 9]; // what lies on each station: motor and step
    let (mut busy, mut visits, mut glued) = ([0.0f64; 9], 0.0f64, Vec::<&str>::new());
    let (mut t, mut hand, mut stands, mut low) = (0.0f64, 0.0f64, 0.0f64, 0usize);
    while low < jobs.len() {
        let now = low..jobs.len().min(low + at_once);
        let person = |k: usize, o: usize| STEPS[o].4 && (o != 1 || core_of(all, jobs[k].1).cups.0 > 1.0);
        let may = |k: usize, o: usize| {
            let (from, to, over, begun, _) = STEPS[o];
            let w = &works[jobs[k].0];
            if end[k][o] < NEVER || !over.iter().all(|x| end[k][*x] <= t) || begun.iter().any(|x| end[k][*x] == NEVER) {
                return false;
            }
            if on[to].is_some_and(|(j, _)| to != NONE && (from != to || j != k)) {
                return false;
            }
            if k == 0 {
                return true;
            }
            let (was, b) = (&works[jobs[k - 1].0], &end[k - 1]);
            // the motor before goes first, its rotor leaves the cutter before new sheets and its wheel ends before the next stator comes
            if b[o] == NEVER || [0, 2].contains(&o) && b[7] == NEVER || o == 5 && b[10] > t {
                return false;
            }
            // no stack waits hot: it goes into the press when the oven and the block will be free for it
            let coated = if b[3] < NEVER { b[3] } else { t + was.coat };
            let left = if b[4] < NEVER { b[4] - t } else { (coated - t).max(0.0) + was.block };
            o != 2 || left <= w.press[0] + w.coat + 2.0 * w.hand
        };
        let mut go = None;
        if t >= stands && t >= hand {
            let can: Vec<(usize, usize)> =
                now.clone().flat_map(|k| (0..15).map(move |o| (k, o))).filter(|&(k, o)| may(k, o)).collect();
            go = match can.iter().find(|&&(k, o)| person(k, o)) {
                None => can.first().copied(),
                Some(&asks) => {
                    let quiet = now.clone().all(|k| {
                        let w = &works[jobs[k].0];
                        (0..15).all(|o| {
                            let e = end[k][o];
                            e == NEVER || e <= t || o == 8 || o == 0 || o == 4 && t >= e - w.block + w.hot
                        })
                    });
                    // a stator that is ready in the oven still goes to its block
                    if quiet && t % day < awake { Some(asks) } else { can.iter().find(|q| q.1 == 4).copied() }
                }
            };
        }
        let Some((k, o)) = go else {
            if on[4].is_some_and(|(j, _)| end[j][10] <= t) {
                on[4] = None; // the hand has laid the ground rotor aside
            }
            while low < jobs.len() && end[low][14] <= t {
                low += 1;
            }
            t += 20.0;
            continue;
        };
        let (w, kind, (from, to, ..)) = (&works[jobs[k].0], jobs[k].1, STEPS[o]);
        let stay = match (person(k, o), o) {
            (false, _) => 0.0,
            (true, 6) => p("grind_hand_s"),
            _ => visit,
        };
        let ways = if [2, 3, 4, 5, 7, 8, 11].contains(&o) { w.hand } else { 0.0 };
        let mut takes = match o {
            0 => w.cut,
            2 => w.press[0],
            3 => w.coat,
            4 => w.block,
            6 => w.grind[0],
            7 => w.press[1],
            8 => p("glue_s"),
            9 => w.wind + stay,
            10 => w.grind[1],
            12 => w.join + stay,
            13 => w.test + stay,
            _ => stay,
        };
        if o == 8 && first && w.joined && !glued.contains(&kind) {
            glued.push(kind);
            takes += glue;
        }
        hand = t + ways;
        end[k][o] = hand + takes;
        if stay > 0.0 {
            (stands, visits) = (t + stay, visits + 1.0);
            for j in now {
                if end[j][0] > t && end[j][0] < NEVER {
                    end[j][0] += stay; // the cutter rests
                }
            }
        }
        busy[to] += takes;
        if from != to && o != 2 {
            on[from] = None; // the stator leaves the rotor in the cutter
        }
        on[to] = Some((k, o));
        on[NONE] = None;
    }
    let share = NAMES.iter().zip(busy).map(|(n, b)| (*n, b / t)).collect();
    Set { days: t / day, share, good, visits: visits / (t / day) }
}

pub fn run(d: &Design) -> Vec<Finding> {
    let p = |n: &str| process(d, n);
    let cell = Cell::read(d);
    let all = cores(d);
    let works: BTreeMap<String, Work> = all.iter().map(|c| (c.name.clone(), work(d, &cell, c))).collect();
    let mut out = tools(d, &cell, &all);
    out.extend(heat(d, &all, &works));
    out.extend(winding(d, &all));
    let Set { days, share, good, visits } = set(d, &all, &works, false, 24.0);
    let first = set(d, &all, &works, true, 24.0).days;
    let shift = set(d, &all, &works, false, 16.0).days;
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
            "{good:.0} motors. Time in use: {}. A person comes {visits:.0} times a day, and the cell comes to rest for it. The first set takes {first:.1} days, because the first rotor of each kind waits a day for its glue. If somebody comes only 16 hours a day, a later set takes {shift:.1} days",
            text.join(", ")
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
        let Set { days, share, visits, .. } = set(&d, &all, &works, false, 24.0);
        assert!(share.iter().all(|s| s.1 > 0.0 && s.1 <= 1.0), "{share:?}");
        assert!(visits > 50.0, "{visits} times a day"); // four or five for each motor
        let shift = set(&d, &all, &works, false, 8.0).days;
        assert!(shift > 2.0 * days, "{shift} days with a person for 8 hours a day, {days} with one always there");
        // the glue of the first rotors: a day for each kind that the cell joins, less because other work goes on and small numbers wait side by side
        let list = d.rows("Motors/inputs/replaces.csv");
        let mut kinds: Vec<&str> =
            list.iter().map(|r| &r["made"]).filter(|m| works[&core_of(&all, m).name].joined).collect();
        kinds.sort_unstable();
        kinds.dedup();
        let more = set(&d, &all, &works, true, 24.0).days - days;
        assert!(more > 0.5 * kinds.len() as f64 && more <= kinds.len() as f64, "{more} days for {kinds:?}");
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
