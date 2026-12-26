//! A two-phase hybrid step motor: 50 teeth on two rotor caps with a magnet between them, 8 poles with 6 teeth.
//!
//! The teeth come from `teeth`, solved with finite elements. The rest is a network of 34 points: caps, pole shoes and
//! yoke, for both halves of the stack. Its branches saturate. The flux has to cross from one half of the stack to the
//! other through the insulation between the sheets, and that is counted.

use std::f64::consts::PI;

use super::MU0;
use super::steel::{self, Grade};
use super::teeth::{Table, Teeth, WAVES};

const POLES: usize = 8;
const N: usize = 2 + 4 * POLES;

/// All lengths in m.
#[derive(Clone, Debug)]
pub struct Shape {
    pub pairs: f64, // teeth of the rotor, 50 for 200 steps
    pub steel: &'static [(f64, f64)],
    pub rotor: f64,   // radius
    pub gap: f64,     // between rotor and stator
    pub tooth_r: f64, // tooth width as a share of the pitch
    pub tooth_s: f64,
    pub deep: f64,       // tooth depth
    pub per_pole: f64,   // teeth on a pole
    pub cap: f64,        // length of one rotor cap
    pub apart: f64,      // between the teeth of two caps
    pub solid: f64,      // steel in a cap: 1 if it is made of one piece
    pub magnet: f64,     // thickness
    pub magnet_out: f64, // radius
    pub magnet_in: f64,
    pub br: f64,       // T, at working temperature
    pub units: f64,    // cap, magnet, cap: how often
    pub pole: f64,     // width of the pole body
    pub neck: f64,     // length of the pole body
    pub yoke: f64,     // width
    pub yoke_r: f64,   // mean radius of the yoke
    pub stacking: f64, // steel in the stack
    pub shoe: f64,     // thickness of the shoe behind the teeth
    pub mouth: f64,    // opening between two shoes
    pub turns: f64,    // on one pole
    pub copper: f64,   // m², one wire
    pub turn: f64,     // mean length of one turn
}

#[derive(Clone, Copy, Debug, Default)]
pub struct State {
    pub torque: f64,
    pub link: [f64; 2], // Wb, flux linkage of both phases
    pub pole: f64,      // T, highest flux density in a pole
    pub yoke: f64,      // T
    pub tooth: f64,     // T, average in the stator tooth that carries most
    pub flux: [f64; 2], // Wb through poles 0 and 1, for the iron losses
}

pub struct Hybrid {
    pub s: Shape,
    pub grade: Grade,
    pub teeth: Teeth,
    pub table: std::sync::Arc<Table>,
}

/// One working point at speed.
#[derive(Clone, Copy, Debug, Default)]
pub struct Point {
    pub torque: f64,
    pub amps: f64, // peak of the sine
    pub angle: f64,
    pub volts: f64,
}

/// Averages over one electrical turn, for a sine of `amps` at `angle` before the flux of the magnet.
#[derive(Clone, Copy, Debug, Default)]
pub struct Turn {
    pub amps: f64,
    pub angle: f64,
    pub torque: f64,
    pub along: f64,  // Wb, flux linkage in line with the magnet
    pub across: f64, // Wb
    pub ripple: f64, // Nm, highest less lowest
    pub swing: f64,  // T, half the change of the flux density in a pole
}

impl Hybrid {
    pub fn new(s: Shape) -> Hybrid {
        let teeth = Teeth {
            pitch: 2.0 * PI * (s.rotor + s.gap / 2.0) / s.pairs,
            gap: s.gap,
            rotor: s.tooth_r,
            stator: s.tooth_s,
            deep: s.deep,
        };
        let grade = Grade::new(s.steel);
        Hybrid { table: Table::of(&teeth, &grade), teeth, grade, s }
    }

    /// The same teeth with another winding or another length.
    pub fn with(&self, change: impl Fn(&mut Shape)) -> Hybrid {
        let mut s = self.s.clone();
        change(&mut s);
        Hybrid { grade: Grade::new(s.steel), s, teeth: self.teeth, table: self.table.clone() }
    }

    pub fn stack(&self) -> f64 {
        self.s.units * (2.0 * self.s.cap + self.s.apart)
    }

    /// Ohm of one phase: four coils in a row.
    pub fn ohm(&self, celsius: f64) -> f64 {
        1.724e-8 * (1.0 + 0.00393 * (celsius - 20.0)) * 4.0 * self.s.turns * self.s.turn / self.s.copper
    }

    /// The branches of the network at one position, ready to be solved for any potentials.
    fn network(&self, at: f64, amps: [f64; 2]) -> Network<'_> {
        let s = &self.s;
        let films = (1.0 - s.stacking) * (2.0 / 3.0 * s.cap + s.apart);
        let ring_way = 2.0 * PI * s.yoke_r / POLES as f64;
        let face = PI * (s.magnet_out.powi(2) - s.magnet_in.powi(2));
        let around = PI * ((s.rotor - s.deep).powi(2) - s.magnet_out.powi(2)).max(0.0) / s.apart;
        let place = |h: usize, k: usize| at / (2.0 * PI) - (s.pairs / POLES as f64) * k as f64 + 0.5 * h as f64;
        Network {
            of: self,
            mmf: std::array::from_fn(|k| s.turns * amps[k % 2] * way(k)),
            place: std::array::from_fn(|i| place(i / POLES, i % POLES)),
            cos: std::array::from_fn(|i| Table::cosines(place(i / POLES, i % POLES))),
            long: s.per_pole * s.cap,
            body: s.pole * s.cap * s.stacking,
            ring: s.yoke * s.cap * s.stacking,
            ring_way,
            // through the sheets: the flux spreads over the length of a cap, so two thirds of it count
            through: [MU0 * s.pole * s.neck / films, MU0 * s.yoke * ring_way / films],
            beside: MU0 * s.cap * (s.shoe / s.mouth + s.neck / (6.0 * s.mouth)),
            drive: s.br * s.magnet / (MU0 * 1.05),
            hold: s.magnet / (MU0 * 1.05 * face) + 2.0 * (1.0 - s.solid) * s.cap / 3.0 / (MU0 * face),
            past: MU0 * (around + 2.0 * PI * s.rotor),
        }
    }

    /// Solves the network. `at` is the electrical angle, `v` the last answer, which is a good start for the next one.
    pub fn state(&self, at: f64, amps: [f64; 2], v: &mut [f64; N]) -> State {
        let net = self.network(at, amps);
        let s = &self.s;
        let mut done = false;
        for _ in 0..200 {
            let (r, k) = net.balance(v);
            let size = r.iter().fold(0.0f64, |a, x| a.max(x.abs()));
            if size < 1e-12 {
                done = true;
                break;
            }
            // all branches grow with their potential, so there is one answer, and it lies downhill along every step
            let step = gauss(k, r);
            let fall = |f: f64| {
                let there: [f64; N] = std::array::from_fn(|i| v[i] + f * step[i]);
                (net.balance(&there).0.iter().zip(&step).map(|(a, b)| a * b).sum::<f64>(), there)
            };
            let first = r.iter().zip(&step).map(|(a, b)| a * b).sum::<f64>();
            let (mut low, mut high) = (0.0, 1.0);
            let (mut now, mut there) = fall(1.0);
            if now < 0.0 {
                for _ in 0..30 {
                    let f = (low + high) / 2.0;
                    (now, there) = fall(f);
                    if now.abs() < 0.1 * first.abs() {
                        break;
                    }
                    if now > 0.0 { low = f } else { high = f }
                }
            }
            *v = there;
        }
        let mut out = net.look(v);
        if !done {
            out.torque = f64::NAN; // never an answer that only looks like one
        }
        let pull = |i: usize| self.table.pull(v[i / POLES] - v[2 + i], net.place[i]);
        out.torque += (0..2 * POLES).map(pull).sum::<f64>() * net.long * s.units * s.pairs / (2.0 * PI);
        out
    }

    pub fn start() -> [f64; N] {
        [0.0; N]
    }

    /// Largest torque against a standing field. Makers state it with the same current in both phases.
    pub fn holding(&self, amps: [f64; 2]) -> f64 {
        let mut v = Hybrid::start();
        (0..48).map(|i| self.state(2.0 * PI * i as f64 / 48.0, amps, &mut v).torque.abs()).fold(0.0, f64::max)
    }

    /// Largest torque without current.
    pub fn detent(&self) -> f64 {
        let mut v = Hybrid::start();
        (0..48).map(|i| self.state(PI * i as f64 / 48.0, [0.0, 0.0], &mut v).torque.abs()).fold(0.0, f64::max)
    }

    /// H of one phase for small currents, the average over the positions.
    pub fn henry(&self) -> f64 {
        let mut v = Hybrid::start();
        let i = 0.05 * 100.0 / self.s.turns;
        let one = |at: f64, v: &mut [f64; N]| {
            (self.state(at, [i, 0.0], v).link[0] - self.state(at, [-i, 0.0], v).link[0]) / (2.0 * i)
        };
        (0..16).map(|k| one(2.0 * PI * k as f64 / 16.0, &mut v)).sum::<f64>() / 16.0
    }

    /// One electrical turn with sine currents.
    pub fn turn(&self, amps: f64, angle: f64) -> Turn {
        const STEPS: usize = 24;
        let mut v = Hybrid::start();
        let mut t = Turn { amps, angle, ..Default::default() };
        let (mut low, mut high) = (f64::INFINITY, f64::NEG_INFINITY);
        let (mut least, mut most) = (f64::INFINITY, f64::NEG_INFINITY);
        for k in 0..STEPS {
            let at = 2.0 * PI * k as f64 / STEPS as f64;
            // the flux of the magnet in phase A follows cos(at), in phase B sin(at)
            let i = [amps * (at + angle).cos(), amps * (at + angle).sin()];
            let s = self.state(at, i, &mut v);
            t.torque += s.torque / STEPS as f64;
            t.along += (s.link[0] * at.cos() + s.link[1] * at.sin()) / STEPS as f64;
            t.across += (s.link[1] * at.cos() - s.link[0] * at.sin()) / STEPS as f64;
            (low, high) = (low.min(s.torque), high.max(s.torque));
            (least, most) = (least.min(s.flux[0]), most.max(s.flux[0]));
        }
        t.ripple = high - low;
        t.swing = (most - least) / 2.0 / (2.0 * self.s.cap * self.s.pole * self.s.stacking);
        t
    }

    /// Turns for all currents up to `peak` and all useful angles, side by side.
    pub fn map(&self, peak: f64) -> Vec<Turn> {
        let tries: Vec<(f64, f64)> = (1..=6)
            .flat_map(|a| (0..=8).map(move |g| (peak * a as f64 / 6.0, PI / 2.0 + g as f64 * PI / 18.0)))
            .collect();
        std::thread::scope(|s| {
            let run: Vec<_> = tries
                .chunks(4)
                .map(|c| s.spawn(move || c.iter().map(|t| self.turn(t.0, t.1)).collect::<Vec<_>>()))
                .collect();
            run.into_iter().flat_map(|t| t.join().unwrap()).collect()
        })
    }

    /// Volts at the terminals of one phase, peak of the sine.
    pub fn volts(&self, t: &Turn, rpm: f64, ohm: f64) -> f64 {
        let w = self.s.pairs * rpm * PI / 30.0;
        let (along, across) = (t.amps * t.angle.cos(), t.amps * t.angle.sin());
        (ohm * along - w * t.across).hypot(ohm * across + w * t.along)
    }

    /// W in the steel of the stator at this speed.
    pub fn iron(&self, t: &Turn, rpm: f64, edge: f64) -> f64 {
        let s = &self.s;
        let f = s.pairs * rpm / 60.0;
        let long = self.stack() * s.stacking * 7650.0;
        let pole = 8.0 * s.pole * s.neck * long;
        let yoke = 2.0 * PI * s.yoke_r * s.yoke * long;
        let teeth = 8.0 * s.per_pole * s.tooth_s * self.teeth.pitch * s.deep * long;
        let in_yoke = t.swing * s.pole / (2.0 * s.yoke);
        let in_teeth = t.swing * s.pole / (s.per_pole * s.tooth_s * self.teeth.pitch);
        edge * (pole * steel::loss(t.swing, f) + yoke * steel::loss(in_yoke, f) + teeth * steel::loss(in_teeth, f))
    }

    /// Largest torque at a speed that the volts allow, less the drag of the steel.
    pub fn best(&self, map: &[Turn], rpm: f64, volts: f64, ohm: f64, edge: f64) -> Point {
        let mut top = Point::default();
        // between two currents of the map everything changes evenly
        for pair in map
            .windows(10)
            .map(|w| (w[0], w[9]))
            .chain(map.iter().take(9).map(|t| (Turn { angle: t.angle, ..zero(map, t) }, *t)))
        {
            for i in 0..=10 {
                let f = i as f64 / 10.0;
                let mix = |a: f64, b: f64| a + (b - a) * f;
                let (a, b) = pair;
                if a.angle != b.angle {
                    continue;
                }
                let t = Turn {
                    amps: mix(a.amps, b.amps),
                    angle: a.angle,
                    torque: mix(a.torque, b.torque),
                    along: mix(a.along, b.along),
                    across: mix(a.across, b.across),
                    ripple: 0.0,
                    swing: mix(a.swing, b.swing),
                };
                let u = self.volts(&t, rpm, ohm);
                let drag = if rpm > 0.0 { self.iron(&t, rpm, edge) / (rpm * PI / 30.0) } else { 0.0 };
                if u <= volts && t.torque - drag > top.torque {
                    top = Point { torque: t.torque - drag, amps: t.amps, angle: t.angle, volts: u };
                }
            }
        }
        top
    }
}

/// The flux without current, taken from the two lowest currents of the map.
fn zero(map: &[Turn], t: &Turn) -> Turn {
    let next = map.iter().find(|x| x.angle == t.angle && x.amps > t.amps * 1.5).unwrap_or(t);
    Turn { along: 2.0 * t.along - next.along, across: 0.0, swing: 2.0 * t.swing - next.swing, ..Default::default() }
}

/// Poles 0 and 4 carry phase A, 2 and 6 the same phase the other way round, 1, 3, 5 and 7 phase B.
fn way(pole: usize) -> f64 {
    if pole / 2 % 2 == 0 { 1.0 } else { -1.0 }
}

struct Network<'a> {
    of: &'a Hybrid,
    mmf: [f64; POLES],
    place: [f64; 2 * POLES], // of the teeth, in pitches
    cos: [[f64; WAVES]; 2 * POLES],
    long: f64, // m of tooth on one pole and half
    body: f64, // m² of steel in a pole
    ring: f64,
    ring_way: f64,
    through: [f64; 2],
    beside: f64,
    drive: f64,
    hold: f64,
    past: f64,
}

/// Points: the two caps, the shoes of both halves, the yoke behind them.
fn shoe(h: usize, k: usize) -> usize {
    2 + h * POLES + k % POLES
}

fn yoke(h: usize, k: usize) -> usize {
    2 + (2 + h) * POLES + k % POLES
}

impl Network<'_> {
    /// Flux and slope of the pole body and of the yoke beside it.
    fn steel(&self, v: &[f64; N], h: usize, p: usize) -> [(f64, f64); 2] {
        let m = self.of;
        [
            m.grade.b((v[shoe(h, p)] - v[yoke(h, p)] + self.mmf[p]) / m.s.neck),
            m.grade.b((v[yoke(h, p)] - v[yoke(h, p + 1)]) / self.ring_way),
        ]
    }

    /// What does not add up at each point, and how it changes with the potentials.
    fn balance(&self, v: &[f64; N]) -> ([f64; N], [[f64; N]; N]) {
        let (m, mut k, mut r) = (self.of, [[0.0f64; N]; N], [0.0f64; N]);
        let mut add = |a: usize, b: usize, flux: f64, slope: f64| {
            r[a] -= flux;
            r[b] += flux;
            k[a][a] += slope;
            k[b][b] += slope;
            k[a][b] -= slope;
            k[b][a] -= slope;
        };
        for h in 0..2 {
            for p in 0..POLES {
                let (f, g) = m.table.flux(v[h] - v[shoe(h, p)], &self.cos[h * POLES + p]);
                add(h, shoe(h, p), f * self.long, g * self.long);
                let [(b, g), (c, e)] = self.steel(v, h, p);
                add(shoe(h, p), yoke(h, p), b * self.body, g * self.body / m.s.neck);
                add(yoke(h, p), yoke(h, p + 1), c * self.ring, e * self.ring / self.ring_way);
                let u = v[shoe(h, p)] - v[shoe(h, p + 1)];
                add(shoe(h, p), shoe(h, p + 1), self.beside * u, self.beside);
            }
        }
        for p in 0..POLES {
            for (a, b, g) in [(shoe(0, p), shoe(1, p), self.through[0]), (yoke(0, p), yoke(1, p), self.through[1])] {
                add(a, b, g * (v[a] - v[b]), g);
            }
        }
        add(1, 0, (self.drive - (v[0] - v[1])) / self.hold, 1.0 / self.hold);
        add(0, 1, self.past * (v[0] - v[1]), self.past);
        // one point is the zero of the potential. The weight is like that of its neighbours
        let ground = yoke(0, 0);
        k[ground][ground] += 1e-6;
        r[ground] -= 1e-6 * v[ground];
        (r, k)
    }

    fn look(&self, v: &[f64; N]) -> State {
        let (m, mut out) = (self.of, State::default());
        for h in 0..2 {
            for p in 0..POLES {
                let (f, _) = m.table.flux(v[h] - v[shoe(h, p)], &self.cos[h * POLES + p]);
                out.tooth = out.tooth.max(f.abs() / (m.s.tooth_s * m.teeth.pitch * m.s.stacking));
                let [(b, _), (c, _)] = self.steel(v, h, p);
                out.pole = out.pole.max(b.abs());
                out.yoke = out.yoke.max(c.abs());
                out.link[p % 2] += way(p) * b * self.body * m.s.turns * m.s.units;
                if p < 2 {
                    out.flux[p] += b * self.body;
                }
            }
        }
        out
    }
}

/// Solves k x = r with the largest pivot of each column.
fn gauss(mut k: [[f64; N]; N], mut r: [f64; N]) -> [f64; N] {
    for c in 0..N {
        let p = (c..N).max_by(|a, b| k[*a][c].abs().total_cmp(&k[*b][c].abs())).unwrap();
        k.swap(c, p);
        r.swap(c, p);
        for i in c + 1..N {
            let f = k[i][c] / k[c][c];
            if f != 0.0 {
                for j in c..N {
                    k[i][j] -= f * k[c][j];
                }
                r[i] -= f * r[c];
            }
        }
    }
    for c in (0..N).rev() {
        r[c] = (r[c] - (c + 1..N).map(|j| k[c][j] * r[j]).sum::<f64>()) / k[c][c];
    }
    r
}
