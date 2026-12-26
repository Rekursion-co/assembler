//! N22 with a sensor in its nest: the real program of the card C1 and the real program of the sensor, moved by the real control program.
//!
//! The control program (design/Control/calibrator.py) sends Modbus frames and moves sled and press, through `ffi`. Between two frames the sled and the
//! press go on in straight lines. Places come from Modules/N22/geometry.csv and electronics/*/nest.csv, never from the recipes of the control program.
//! At the end `report` puts the calibrated sensor in front of known distances, forces and lights and says what it shows.

use g1_core::Variant;
use sense::{Sensor, Table};
use serde_json::{Value, json};
use t1_core::T1;

use super::light_beam::{self as light, Gate};
use super::triangulation::{
    Eye, Flaws, Optics, PAPER, Page, Piece as Glass, Sensor as Distance, Target, flaws, the_variant,
};
use super::values::Dice;
use crate::models::nest_bench::{BOW, Bench, Errors, GAIN, Piece};
use crate::models::{force_button, metal_switch};
use crate::table::Design;

/// The cells break above this many times their range (pages of Phidgets 3138 and 3133).
const BREAKS: f64 = 1.2;
const RANGE: [f64; 2] = [980.665, 49.033];
/// The receiver above the nest shows light through 10 kOhm and a diode at contact 5: (24 V - 1.4 V) / 10 kOhm.
const DARK_MA: f64 = 2.26;
/// White PETG with matt paint. ASSUMED, like paper.
const WHITE: f64 = 0.85;

enum Kind {
    Distance(Box<Distance>),
    Gate(Box<Gate>),
    Metal(Box<metal_switch::Whole>),
    Force(Box<force_button::Whole>),
}

/// Where everything stands and what one real machine has as errors.
#[derive(Clone, Debug, Default)]
struct Place {
    sled: f64,
    press: f64,
    /// General output of the card: feeds both light gates above the nest.
    output: bool,
    /// Front of the white target, y of contact 3 while a sensor is laid in, plane of the nest.
    white: f64,
    load: f64,
    plane: f64,
    /// y and z of the tips at rest: 981 N, 49 N, steel target.
    tips: [(f64, f64); 3],
    /// y of the card, z of its lower side.
    card: (f64, f64),
    lamp: f64,
    eye: f64,
    /// z of both windows above.
    window: f64,
    /// Light of the sender above at 100 mm, nW/mm2, as the program knows it and as it is.
    lamp_light: f64,
}

pub struct Unit {
    kind: Kind,
    at: Place,
    /// y and z of the spot that is measured, from contact 3.
    spot: (f64, f64),
    /// Error of the place in mm: spindle, height of the sensor.
    late: f64,
    scale: super::triangulation::Bench,
    middle: f64,
    /// Output: gain and zero of one piece.
    gain: f64,
    zero: f64,
    dead: bool,
    volts: f64,
    ring: f64,
    shown: f64,
    before: f64,
    held: Option<u32>,
    now: u32,
    windows: f64,
    took: f64,
    /// Lamp and eye of this gate against the usual piece.
    lamp: f64,
    eye: f64,
    echo: (f64, f64),
    lit: bool,
    /// Volts of the feed that this sensor stands.
    feed: (f64, f64),
    /// Share of the light of a distance sensor that comes back.
    white: f64,
    /// N that a cracked button still feels when they are gone.
    stuck: f64,
}

impl Unit {
    /// y of the measured spot.
    fn y(&self) -> f64 {
        self.at.load + self.at.sled + self.spot.0
    }

    /// Light from the gates above, or back from the card, nW/mm2.
    fn light(&mut self, variant: Variant) -> f64 {
        let a = &self.at;
        let mm = |z: f64| z - a.press - a.plane - self.spot.1;
        let contact = a.load + a.sled;
        match variant {
            Variant::Receiver if a.output => {
                // the lamp stands above the eye when contact 3 is at `lamp`
                let mm = mm(a.window);
                let deg = ((contact - a.lamp) / mm).atan().to_degrees();
                light::beam(mm, (deg, deg)) / light::beam(100.0, (0.0, 0.0)) * a.lamp_light
            }
            Variant::Surface if (contact - a.card.0).abs() < 8.0 => {
                let mm = (mm(a.card.1) * 100.0).round() / 100.0;
                if self.echo.0 != mm {
                    self.echo = (mm, light::echo(mm, WHITE, 12.0));
                }
                self.echo.1
            }
            // the lid of the bench, clear plastic 55 mm above, sends 4 % of a mirror back: not more than a grey card does
            Variant::Surface => light::echo(55.0, 0.1, 60.0),
            _ => 0.0,
        }
    }

    fn gap(&self) -> f64 {
        let (y, z) = self.at.tips[2];
        if (self.y() - y).abs() < 0.5 { z - self.at.press - self.at.plane - self.spot.1 + self.late } else { 30.0 }
    }

    fn sensor(&mut self) -> &mut dyn Sensor {
        match &mut self.kind {
            Kind::Distance(s) => &mut **s,
            Kind::Gate(s) => &mut **s,
            Kind::Metal(s) => &mut **s,
            Kind::Force(s) => &mut **s,
        }
    }

    fn target(&self, at: f64) -> Target {
        // other speckle after each 14 um
        Target { at, white: self.white, speckle: (1.0, 1000 + (at / 0.014).round() as i64 as u64), ..PAPER }
    }

    /// Volts or milliamperes of a distance sensor for the steps of its converter.
    fn distance_output(&mut self, code: u16) {
        let Kind::Distance(s) = &self.kind else { return };
        let volts = f64::from(code) / 65536.0 * 3.0;
        if s.variant.volts {
            self.volts = volts * 1.75 * (1.0 + self.gain) + self.zero;
        } else {
            self.ring = volts * 10.0 * (1.0 + self.gain) + self.zero;
        }
    }
}

impl Sensor for Unit {
    fn who(&self) -> (u8, u8) {
        match &self.kind {
            Kind::Distance(s) => s.who(),
            Kind::Gate(s) => s.who(),
            Kind::Metal(s) => s.who(),
            Kind::Force(s) => s.who(),
        }
    }
    fn version(&self) -> u16 {
        1
    }
    fn chip(&self) -> [u8; 12] {
        *b"simulated 01"
    }
    fn raw(&mut self, power: u8) -> (i32, u16, i16) {
        let was = if let Kind::Distance(s) = &self.kind { s.camera.ms } else { 0.0 };
        let got = self.sensor().raw(power);
        self.took = match &self.kind {
            Kind::Distance(s) => s.camera.ms - was,
            Kind::Gate(_) => f64::from(1u32 << power) * 0.12,
            _ => 0.0,
        };
        got
    }
    fn store(&mut self, t: &Table) -> bool {
        self.sensor().store(t)
    }
    fn value(&mut self) -> (Option<i32>, bool) {
        self.took = 0.0;
        self.sensor().value()
    }
    fn limit(&mut self, on: i32, off: i32) -> bool {
        self.sensor().limit(on, off)
    }
    fn hold(&mut self, value: i32) {
        self.held = Some(self.now);
        self.sensor().hold(value);
    }
}

impl Piece for Unit {
    fn ms(&mut self, now: u32, nest: f64, force: f64, _: f64) -> f64 {
        self.now = now;
        // too many volts burn it, too few do not start it
        self.dead |= nest > self.feed.1;
        if self.dead || nest < self.feed.0 {
            (self.volts, self.ring) = (0.0, 0.0);
            return 0.0;
        }
        let still = (self.at.sled - self.before).abs() < 1e-5;
        self.before = self.at.sled;
        let far = self.at.white - self.y();
        let gap = self.gap();
        let kind = if let Kind::Gate(g) = &self.kind { Some(g.variant) } else { None };
        let seen = kind.map_or(0.0, |v| self.light(v)) * self.lamp_or_eye(kind);
        match &mut self.kind {
            Kind::Distance(s) => {
                if self.held.is_some_and(|t| now.wrapping_sub(t) > 10_000) {
                    s.release();
                    self.held = None;
                }
                if !still {
                    s.camera.ms = s.camera.ms.max(f64::from(now)); // pictures of a moving target are left out
                    return self.volts;
                }
                let at = self.scale.really(far, self.middle);
                if (at - self.shown).abs() > 2e-4 {
                    self.shown = at;
                    let t = self.target(at);
                    let Kind::Distance(s) = &mut self.kind else { unreachable!() };
                    s.camera.show(t);
                }
                let mut code = None;
                let Kind::Distance(s) = &mut self.kind else { unreachable!() };
                while s.camera.ms < f64::from(now) {
                    let seen = s.step();
                    code = Some(s.code(seen));
                }
                if let Some(c) = code {
                    self.distance_output(c);
                }
                self.volts
            }
            Kind::Gate(g) => {
                g.front.flash = light::steps(seen);
                self.windows += 1000.0 / f64::from(g1_core::PERIOD);
                let mut on = self.volts > 0.0;
                while self.windows >= 1.0 {
                    self.windows -= 1.0;
                    on = g.step();
                }
                self.lit = on && g.variant == Variant::Sender;
                self.volts = if on { nest - 1.0 } else { 0.0 };
                self.volts
            }
            Kind::Metal(s) => s.ms(now, nest, force, gap),
            Kind::Force(s) => s.ms(now, nest, force + self.stuck, 0.0),
        }
    }

    fn ring(&self) -> f64 {
        if let Kind::Distance(s) = &self.kind
            && !s.variant.volts
        {
            return self.ring;
        }
        if !self.at.output {
            return 0.0;
        }
        // the receiver above: dark means on
        let a = &self.at;
        let mm = a.window - a.press - a.plane - self.spot.1;
        let deg = ((a.load + a.sled - a.eye) / mm).atan().to_degrees();
        let sees = if self.lit { light::beam(mm, (deg, deg)) * self.lamp } else { 0.0 };
        if sees > light::beam(100.0, (0.0, 0.0)) / 2.0 { 0.0 } else { DARK_MA }
    }

    fn alive(&self) -> bool {
        !self.dead
    }

    fn late(&self) -> u32 {
        self.took as u32
    }
}

impl Unit {
    fn lamp_or_eye(&self, v: Option<Variant>) -> f64 {
        match v {
            Some(Variant::Receiver) => self.eye,
            Some(Variant::Surface) => self.eye * self.lamp,
            _ => 0.0,
        }
    }
}

pub struct Nest {
    b: Bench<Unit>,
    late: f64,
    /// N/mm of the force button with nest, cell and frame. 0: nothing there.
    stiff: f64,
    high: f64,
    cracked: bool,
    highest: f64,
    /// Highest force on both cells.
    most: [f64; 2],
    turned: bool,
    mute: Option<u32>,
    frames: u32,
}

/// Which sensor: "T1 30", "G1 R", "I1", "F1 222 N".
pub fn new(d: &Design, sensor: &str, seed: u64, fault: &str) -> Option<Nest> {
    let mut dice = Dice::new(seed.wrapping_mul(7919) + 5);
    let of = |dice: &mut Dice, half: f64| dice.between(-half, half);
    let (kind, variant) = sensor.split_once(' ').unwrap_or((sensor, sensor));
    let variant = if fault == "other variant" { "25" } else { variant };
    let g = d.rows("Modules/N22/geometry.csv");
    let geo =
        |n: &str| g.iter().find(|r| &r["name"] == n).unwrap_or_else(|| panic!("no {n} in geometry.csv")).f("value");
    let name = if kind == "T1" { format!("T{variant}") } else { variant.to_string() };
    let nest = d.rows(&format!("../electronics/{kind}/nest.csv"));
    let lies = if name == "ref" { "R" } else { &name };
    let place = |what: &str| {
        let r = nest.iter().find(|r| &r["variant"] == lies && &r["what"] == what);
        r.map(|r| (r.f("y_mm"), r.f("z_mm")))
    };
    let late = if kind == "I1" { of(&mut dice, 0.03) } else { of(&mut dice, 0.15) };
    let at = Place {
        white: geo("white_y") + if kind == "T1" { of(&mut dice, 0.1) } else { 0.0 },
        load: geo("load_y"),
        plane: geo("plane_z"),
        tips: ["force_1000", "force_50", "metal"].map(|n| (geo(&format!("{n}_y")), geo(&format!("{n}_z")))),
        card: (geo("card_y"), geo("card_z")),
        lamp: geo("lamp_y"),
        eye: geo("eye_y"),
        window: geo("ref_z"),
        lamp_light: geo("lamp_light") * (1.0 + of(&mut dice, 0.15)),
        ..Place::default()
    };
    let mut middle = 0.0;
    let (gain, zero) = (of(&mut dice, 0.005), of(&mut dice, 0.004));
    let kind = match kind {
        "T1" => {
            let o = Optics::read(d, &name);
            middle = o.middle;
            let f: Flaws = flaws(&mut dice);
            let eye = Eye::new(Glass::new(&o, f), Target { at: o.middle, ..PAPER }, seed);
            Kind::Distance(Box::new(T1::new(eye, Page::default(), the_variant(&o), Box::new([0; t1_core::PIXELS]))))
        }
        "G1" => {
            let v = match variant {
                "S" => Variant::Sender,
                "R" | "ref" => Variant::Receiver,
                _ => Variant::Surface,
            };
            Kind::Gate(Box::new(Gate::new(light::Eye::new(0.0, seed), light::Page::default(), v)))
        }
        "I1" => Kind::Metal(Box::new(metal_switch::whole(d, 0.0)?)),
        _ => {
            let gain = if fault == "output" { 0.08 } else { of(&mut dice, 0.012) };
            Kind::Force(Box::new(force_button::whole(d, variant, gain, zero)?))
        }
    };
    let range = if let Kind::Force(_) = kind { crate::table::num(variant.trim_end_matches(" N")) } else { 0.0 };
    let (weak, usual) = if fault == "weak" { (0.3, 0.3) } else { (dice.between(0.65, 1.15), dice.between(0.75, 1.1)) };
    let unit = Unit {
        spot: place("middle").or(place("beam"))?,
        late,
        scale: super::triangulation::Bench::new(&mut dice),
        middle,
        gain,
        zero: if let Kind::Distance(_) = kind { zero } else { 0.0 },
        dead: fault == "dead sensor",
        volts: 0.0,
        ring: 0.0,
        shown: f64::INFINITY,
        before: 0.0,
        held: None,
        now: 0,
        windows: 0.0,
        took: 0.0,
        lamp: weak,
        eye: usual,
        echo: (f64::NAN, 0.0),
        lit: false,
        // FX29 and so F1: 5 V. All others 18 to 30 V
        feed: if range > 0.0 { (4.5, 5.6) } else { (18.0, 30.0) },
        kind,
        at,
        white: if fault == "blind" { 0.0 } else { PAPER.white },
        stuck: 0.0,
    };
    let small = usize::from(range <= RANGE[1]);
    let mut e = Errors { gain: [0.0; 2], bow: [0.0; 2], out: (of(&mut dice, 500.0), of(&mut dice, 1000.0)) };
    (e.gain[small], e.bow[small]) = (of(&mut dice, GAIN), of(&mut dice, BOW[small]));
    let mut b = Bench::new(unit, e);
    b.loaded = Some(0);
    b.open = fault == "bridge open";
    b.lid = [true; 2];
    Some(Nest {
        b,
        late,
        stiff: if fault == "empty nest" { 0.0 } else { range / dice.between(0.25, 0.5) },
        high: 0.0,
        cracked: fault == "hysteresis",
        highest: 0.0,
        most: [0.0; 2],
        turned: fault == "scale turned",
        mute: (fault == "card silent").then_some(400),
        frames: 0,
    })
}

impl Nest {
    /// Goes on for `ms` milliseconds, sled and press in straight lines to these places.
    pub fn step(&mut self, ms: u32, sled: f64, press: f64) {
        let (s0, p0) = (self.b.piece.at.sled, self.b.piece.at.press);
        for k in 1..=ms {
            let part = f64::from(k) / f64::from(ms);
            let output = self.b.card.want.output;
            let a = &mut self.b.piece.at;
            (a.sled, a.press, a.output) = (s0 + (sled - s0) * part, p0 + (press - p0) * part, output);
            let (tips, plane, press) = (a.tips, a.plane, a.press);
            self.b.place = if self.turned { a.sled } else { -a.sled };
            let (y, spot) = (self.b.piece.y(), self.b.piece.spot.1);
            let mut f = 0.0;
            for (i, (at, z)) in tips.iter().take(2).enumerate() {
                if self.stiff > 0.0 && (y - at).abs() < 0.5 {
                    self.high = spot + self.late;
                    f = (self.stiff * (press - (z - plane - self.high))).max(0.0);
                    self.b.loaded = Some(i);
                    self.most[i] = self.most[i].max(f);
                }
            }
            self.highest = self.highest.max(f);
            self.b.force = f;
            self.b.piece.dead |= self.most.iter().zip(RANGE).any(|(m, r)| *m > BREAKS * r);
            self.b.run(1);
        }
    }

    pub fn lid(&mut self, closed: [bool; 2]) {
        self.b.lid = closed;
    }

    pub fn frame(&mut self, q: &[u8]) -> Vec<u8> {
        self.frames += 1;
        if self.mute.is_some_and(|n| self.frames > n) {
            return vec![];
        }
        if self.cracked {
            // the solder of the cap gives way: the button still feels some of the force that is gone
            self.b.piece.stuck = 0.04 * (self.highest - self.b.force);
        }
        self.b.frame(q).unwrap_or_default()
    }

    /// What the finished sensor shows for known things: [name, true, shown].
    pub fn report(&mut self) -> Value {
        let b = &mut self.b;
        let mut out = vec![];
        let start = b.clock() + 20_000;
        let u = &mut b.piece;
        (u.held, u.now) = (None, start);
        let mut now = start;
        match &mut u.kind {
            Kind::Distance(s) => {
                s.release();
                s.camera.ms = f64::from(start);
                let (half, volts, o) = (f64::from(s.variant.half) / 1e6, s.variant.volts, u.middle);
                for i in 0..9 {
                    let x = half * 0.98 * (f64::from(i) / 4.0 - 1.0);
                    let mut sum = 0.0;
                    for k in 0..16u64 {
                        let t = Target { at: o + x, speckle: (1.0, 90_000 + 16 * i as u64 + k), ..PAPER };
                        let Kind::Distance(s) = &mut u.kind else { unreachable!() };
                        s.camera.show(t);
                        (0..14).for_each(|_| {
                            s.step();
                        });
                        for _ in 0..12 {
                            let Kind::Distance(s) = &mut u.kind else { unreachable!() };
                            let seen = s.step();
                            let c = s.code(seen);
                            u.distance_output(c);
                            sum += if volts { u.volts / 5.0 } else { (u.ring - 4.0) / 16.0 } / 192.0;
                        }
                    }
                    out.push(json!(["mm", x, (2.0 * sum - 1.0) * half]));
                }
            }
            Kind::Force(s) => {
                let top = s.range();
                for i in 0..=8 {
                    let f = top * f64::from(i) / 8.0;
                    let mut sum = 0.0;
                    for k in 0..260 {
                        now += 1;
                        let v = s.ms(now, 5.0, f, 0.0);
                        sum += if k >= 60 { v / 200.0 } else { 0.0 };
                    }
                    out.push(json!(["N", f, (sum - 0.5) / 4.0 * top]));
                }
            }
            Kind::Metal(s) => {
                let mut was = false;
                let ways =
                    (0..200).map(|i| 3.2 - 0.01 * f64::from(i)).chain((0..200).map(|i| 1.2 + 0.01 * f64::from(i)));
                for gap in ways {
                    for _ in 0..6 {
                        now += 1;
                        let on = s.ms(now, 24.0, 0.0, gap) > 5.0;
                        if on != was {
                            out.push(json!([if on { "on" } else { "off" }, if on { 1.85 } else { 2.03 }, gap]));
                            was = on;
                        }
                    }
                }
            }
            Kind::Gate(g) => {
                let v = g.variant;
                // the reference receiver above the nest switches at fifty times the light of the others
                let step = f64::from(g.kept.on) / 2000.0;
                let mut find = |to: &mut dyn FnMut(i32) -> f64| {
                    let mut was = None;
                    let mut at = vec![];
                    for i in 0..600 {
                        g.front.flash = to(i);
                        let mut on = false;
                        (0..12).for_each(|_| on = g.step());
                        if was.is_some_and(|w| w != on) {
                            at.push(f64::from(i));
                        }
                        was = Some(on);
                    }
                    at.first().copied()
                };
                match v {
                    Variant::Receiver => {
                        let eye = u.eye;
                        let i = find(&mut |i| light::steps(f64::from(i) * step) * eye);
                        out.push(json!(["nW/mm2", 0.0, i.map(|i| i * step)]));
                    }
                    Variant::Surface => {
                        let own = u.eye * u.lamp;
                        let far = |i: i32| 62.0 - 0.1 * f64::from(i);
                        let i = find(&mut |i| light::steps(light::echo(far(i), WHITE, 30.0)) * own);
                        out.push(json!(["mm to white", 25.0, i.map(|i| far(i as i32))]));
                    }
                    Variant::Sender => out.push(json!(["sends", 1.0, f64::from(u8::from(g.kept.table.sound()))])),
                }
            }
        }
        json!({"dead": self.b.piece.dead, "most_N": self.most, "shows": out, "seconds": self.b.clock() / 1000})
    }
}
