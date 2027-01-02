//! Heat: the windings and bodies of the motors, the solder oven with its board, the cabinets and the room.

use super::motors::Motor;
use super::values::Values;

const SIDE: f64 = 0.12 * 0.16; // m², one side of the board of the first product
const COPPER: f64 = 0.0039; // for each kelvin, the resistance of warm copper

/// Winding and body of every motor. Fed with the heat that the motors have lost.
pub struct Warmth {
    room: f64,
    pub body: Vec<f64>,
    pub wind: Vec<f64>,
    pub top_body: Vec<f64>,
    pub top_wind: Vec<f64>,
}

impl Warmth {
    pub fn new(n: usize, p: &Values) -> Warmth {
        let room = p.get("air.room_C");
        let v = vec![room; n];
        Warmth { room, body: v.clone(), wind: v.clone(), top_body: v.clone(), top_wind: v }
    }

    pub fn step(&mut self, i: usize, x: &Motor, joule: f64, dt: f64) {
        let (body, wind) = (&mut self.body[i], &mut self.wind[i]);
        let joule = joule * (1.0 + COPPER * (*wind - 25.0).max(0.0) * 0.8);
        let flow = (*wind - *body) / x.wind_r;
        *wind += (joule - flow * dt) / x.wind_c;
        *body += dt * (flow - (*body - self.room) / x.body_r) / x.body_c;
        self.top_body[i] = self.top_body[i].max(*body);
        self.top_wind[i] = self.top_wind[i].max(*wind);
    }
}

/// Where winding and body end when this heat goes on for ever: (body, winding).
pub fn steady(x: &Motor, watts: f64, room: f64) -> (f64, f64) {
    let (mut w, mut wind) = (watts, room);
    for _ in 0..30 {
        wind = room + w * (x.body_r + x.wind_r);
        w = watts * (1.0 + COPPER * (wind.min(400.0) - 25.0).max(0.0) * 0.8);
    }
    (room + w * x.body_r, wind)
}

const LAYERS: usize = 8;
const THICK: f64 = 0.024; // m, design/Machines/N09/parts.csv
const METAL_M2: f64 = 0.05;

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Broken {
    No,
    Relay,  // the heater relay is welded shut
    Fan,    // the fan stands
    Dead,   // the heater gives no heat
    Sensor, // the wire of one thermocouple is broken
}

/// What goes through the paste at one place of the board.
#[derive(Clone, Copy, Debug, Default)]
pub struct Solder {
    pub peak: f64,   // °C
    pub liquid: f64, // s above 217 °C
    pub soak: f64,   // s from 140 to 170 °C on the way up
    pub rise: f64,   // K/s, steepest
    pub ramp: f64,   // K/s, on average from the room to the peak
    pub fall: f64,   // K/s, on average from the peak to 150 °C
    first: Option<(f64, f64)>,
    last: f64,
    top_t: f64,
    waits: f64,
}

impl Solder {
    fn see(&mut self, at: f64, t: f64, dt: f64) {
        let (t0, begin) = *self.first.get_or_insert((at, t));
        if t > self.peak {
            (self.peak, self.top_t) = (t, at);
            self.soak += self.waits; // the time counts on the way up only
            (self.waits, self.fall) = (0.0, 0.0);
            self.ramp = (t - begin) / (at - t0).max(1.0);
        }
        self.liquid += if t > 217.0 { dt } else { 0.0 };
        self.waits += if 140.0 < t && t < 170.0 { dt } else { 0.0 };
        if at > t0 {
            self.rise = self.rise.max((t - self.last) / dt);
        }
        if self.peak > 150.0 && t <= 150.0 && self.fall == 0.0 && at > self.top_t {
            self.fall = (self.peak - t) / (at - self.top_t);
        }
        self.last = t;
    }
}

/// N09: heating element, air, inside metal, insulation in eight layers, and the board at its best and worst place.
#[derive(Clone)]
pub struct Oven {
    film: f64,
    give: f64,
    heater_j_k: f64,
    wall_m2: f64,
    wall_k: f64,
    wall_c: f64, // J/K of one layer
    metal_j_k: f64,
    board_j_k: f64,
    spread: f64,
    leak: f64,
    cooling: f64,
    on_board: f64,
    sensor_s: f64,
    watts: f64,
    pub limit: f64,
    room: f64,
    wall: [f64; LAYERS],
    pub hot: f64,
    pub air: f64,
    metal: f64,
    pub board: [f64; 2], // where the air blows best and worst
    seen: [f64; 2],
    pub open: bool, // the limit relay: stays open until a person resets it
    pub broken: Broken,
    pub t: f64,
    kept: f64,
    pub trace: Vec<[f64; 5]>, // each second: time, air, both places of the board, sensor
    pub solder: [Solder; 2],
    pub joule: f64,
}

/// The orders of the control program for the oven.
#[derive(Clone, Copy, Default)]
pub struct Orders {
    pub heater: bool,
    pub fan: bool,
    pub cooling: bool,
    pub power: bool, // the supply is there
}

impl Oven {
    pub fn new(p: &Values, watts: f64, limit: f64) -> Oven {
        let room = p.get("air.room_C");
        let wall_m2 = p.get("oven.wall_m2");
        let dx = THICK / LAYERS as f64;
        Oven {
            film: p.get("oven.film_W_m2K"),
            give: p.get("oven.heater_W_K"),
            heater_j_k: p.get("oven.heater_J_K"),
            wall_m2,
            wall_k: p.get("oven.wall_W_mK"),
            wall_c: wall_m2 * dx * p.get("oven.wall_kg_m3") * p.get("oven.wall_J_kgK"),
            metal_j_k: p.get("oven.metal_J_K"),
            board_j_k: p.get("oven.board_J_K"),
            spread: p.get("oven.spread"),
            leak: p.get("oven.leak_W_K"),
            cooling: p.get("oven.cooling_W_K"),
            on_board: p.get("oven.sensor_on_board"),
            sensor_s: p.get("oven.sensor_s"),
            watts,
            limit,
            room,
            wall: [room; LAYERS],
            hot: room,
            air: room,
            metal: room,
            board: [room; 2],
            seen: [room; 2],
            open: false,
            broken: Broken::No,
            t: 0.0,
            kept: 0.0,
            trace: vec![],
            solder: Default::default(),
            joule: 0.0,
        }
    }

    pub fn step(&mut self, dt: f64, o: Orders) {
        let on = o.heater || self.broken == Broken::Relay;
        let q = if o.power && !self.open && self.broken != Broken::Dead && on { self.watts } else { 0.0 };
        let blows = o.fan && o.power && self.broken != Broken::Fan;
        let film = self.film * if blows { 1.0 } else { 0.35 };
        self.joule += q * dt;
        let give = self.give * if blows { 1.0 } else { 0.25 } * (self.hot - self.air);
        self.hot += dt * (q - give) / self.heater_j_k;
        let (area, k, dx) = (self.wall_m2, self.wall_k, THICK / LAYERS as f64);
        let into = area * (self.air - self.wall[0]) / (1.0 / film + dx / 2.0 / k);
        let mut flow = [0.0; LAYERS + 1];
        flow[0] = into;
        for i in 1..LAYERS {
            flow[i] = area * k / dx * (self.wall[i - 1] - self.wall[i]);
        }
        flow[LAYERS] = area * (self.wall[LAYERS - 1] - self.room) / (1.0 / 9.0 + dx / 2.0 / k);
        for (i, w) in self.wall.iter_mut().enumerate() {
            *w += dt * (flow[i] - flow[i + 1]) / self.wall_c;
        }
        let metal = film * METAL_M2 * (self.air - self.metal);
        self.metal += dt * metal / self.metal_j_k;
        let along = 0.05 * (self.board[0] - self.board[1]);
        let mut to_board = 0.0;
        for (t, z) in self.board.iter_mut().zip([1.0, -1.0]) {
            let b = film * SIDE * (1.0 + z * self.spread) * (self.air - *t);
            to_board += b;
            *t += dt * (b - z * along) / (self.board_j_k / 2.0);
        }
        let draw = if o.cooling && o.power { self.cooling } else { 0.0 };
        let out = (self.leak + draw) * (self.air - self.room);
        self.air += dt * (give - into - metal - to_board - out) / 15.0; // J/K of four litres of air, fan wheel and thin parts
        for (s, b) in self.seen.iter_mut().zip(self.board) {
            let real = (1.0 - self.on_board) * self.air + self.on_board * b;
            *s += (real - *s) * (dt / self.sensor_s).min(1.0);
        }
        self.open |= self.hot * 0.3 + self.air * 0.7 > self.limit; // its thermocouple sits near the element
        self.t += dt;
        if self.t - self.kept >= 1.0 - 1e-9 {
            let gone = self.t - self.kept;
            self.kept = self.t;
            self.solder.iter_mut().zip(self.board).for_each(|(s, t)| s.see(self.t, t, gone));
            self.trace.push([self.t, self.air, self.board[0], self.board[1], self.seen[0]]);
        }
    }

    /// What the thermocouple on channel 1 or 2 shows. The two differ by up to 1.5 K at 200 K above the room.
    pub fn shows(&self, channel: u32) -> f64 {
        if self.broken == Broken::Sensor && channel == 1 {
            return 1370.0; // an open wire reads as the top of the scale
        }
        let i = (channel as usize).clamp(1, 2) - 1;
        self.seen[i] + [1.5, -1.5][i] * (self.seen[i] - self.room) / 200.0
    }

    /// The insulation is warm from the board before, the inside is cool again.
    pub fn warm_wall(&mut self, by: f64) {
        for (i, w) in self.wall.iter_mut().enumerate() {
            *w += by * (1.0 - i as f64 / (LAYERS - 1) as f64);
        }
    }

    #[cfg(test)]
    fn stored(&self) -> f64 {
        let k = |t: f64| t - self.room;
        k(self.hot) * self.heater_j_k
            + k(self.air) * 15.0
            + k(self.metal) * self.metal_j_k
            + self.board.iter().map(|b| k(*b) * self.board_j_k / 2.0).sum::<f64>()
            + self.wall.iter().map(|w| k(*w) * self.wall_c).sum::<f64>()
    }
}

/// Air inside a cabinet whose devices lose so much heat.
pub fn cabinet(watts: f64, p: &Values, fans: f64) -> f64 {
    p.get("air.room_C") + watts / (fans * p.get("cabinet.fan_m3_h") * 0.33 + p.get("cabinet.wall_W_K"))
}

/// Temperature of the room for each minute of a day: heat of the factory, two people and the lights against the walls and the air that the extraction draws in.
pub fn room(watts: f64, p: &Values, air_m3_h: f64, hours: f64) -> Vec<f64> {
    let outside = p.get("air.outside_C");
    let (mut t, mut structure) = (outside, outside);
    let (volume, wall_w_k, dt) = (p.get("room.volume_m3"), p.get("room.wall_W_K"), 60.0);
    let air = volume * 1.2 * 1005.0;
    let floor = volume / 3.5; // m², for a height of 3.5 m
    let steps = (hours * 60.0) as usize;
    (0..steps)
        .map(|_| {
            let q = watts + p.get("room.people_W") + p.get("room.lights_W");
            let loss = air_m3_h * 0.33 * (t - outside);
            let wall = 3.0 * wall_w_k * (t - structure);
            // the inside of walls and floor takes up heat too: about 60 kJ/K for each square metre of a light building
            structure += dt * (wall - wall_w_k * (structure - outside)) / (60e3 * floor);
            t += dt * (q - loss - wall) / (air * 5.0); // five times the air: furniture and thin steel follow at once
            t
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::table::Design;

    fn values() -> Values {
        Values::new(&Design::here(), "likely")
    }

    #[test]
    fn no_heat_gets_lost_in_the_oven() {
        // tight walls and no leak: everything that the element gives must be found again
        let mut p = values().with("oven.leak_W_K", 0.0);
        p.set("oven.wall_W_mK", 1e-9);
        let mut o = Oven::new(&p, 600.0, 1e9);
        (0..2000).for_each(|_| o.step(0.05, Orders { heater: true, fan: true, cooling: false, power: true }));
        let (there, gave) = (o.stored(), 600.0 * 100.0);
        assert!((there / gave - 1.0).abs() < 1e-3, "{there} J of {gave} J");
    }

    #[test]
    fn a_body_cools_along_an_exponential() {
        // the board alone in air of a fixed temperature: T = T0·exp(-t·hA/C)
        let p = values();
        let (h, c) = (p.get("oven.film_W_m2K") * SIDE, p.get("oven.board_J_K") / 2.0);
        let mut t = 100.0;
        (0..2000).for_each(|_| t -= 0.05 * h * t / c);
        assert!((t - 100.0 * (-100.0 * h / c).exp()).abs() < 0.05);
    }

    #[test]
    fn the_limit_relay_stays_open() {
        let mut o = Oven::new(&values(), 600.0, 60.0);
        let on = Orders { heater: true, fan: true, cooling: false, power: true };
        (0..20000).for_each(|_| o.step(0.05, on));
        assert!(o.open && o.air < 60.0, "{}", o.air);
    }

    #[test]
    fn a_cabinet_with_one_fan_gets_warmer() {
        let p = values();
        assert!(cabinet(300.0, &p, 1.0) > cabinet(300.0, &p, 2.0));
        assert_eq!(cabinet(0.0, &p, 2.0), p.get("air.room_C"));
    }
}
