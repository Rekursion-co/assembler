//! One motor as the control program sees it: states and control word after CiA 402, brake, faults, settings.

use crate::RATE;
use crate::maths::abs;
use crate::motor::{Motor, Power, Sense, Setting, Trouble};

/// Error codes of object 603Fh. IEC 61800-7-201 lists those below 9000h.
pub mod error {
    pub const SHORT: u16 = 0x2320;
    pub const CURRENT: u16 = 0x2310;
    pub const HIGH: u16 = 0x3210;
    pub const LOW: u16 = 0x3220;
    pub const HOT: u16 = 0x4210;
    pub const ENCODER: u16 = 0x7305;
    pub const NETWORK: u16 = 0x7500;
    pub const LAG: u16 = 0x8611;
    pub const JUMP: u16 = 0x8612;
    /// Own codes.
    pub const NO_MOTOR: u16 = 0xFF01;
    pub const BRAKE: u16 = 0xFF02;
}

/// Current that one channel carries for ever, A. The largest is `Guards::most`.
pub const STEADY: f32 = 4.0;
/// Current in one winding that no order can explain, A. The amplifiers see 6.4 A.
const TOO_MUCH: f32 = 6.2;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum State {
    Off,
    Ready,
    On,
    /// The motor learns where it stands and the brake opens.
    Starting,
    Enabled,
    /// The brake shuts, the motor still holds.
    Closing,
    Fault,
}

/// Settings of one motor, with the numbers of the objects that carry them.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Table {
    /// 2301h: 1 open loop, 2 closed loop.
    pub loop_kind: u16,
    /// 2302h: counts and pulses for one turn.
    pub counts: u16,
    /// 2303h: largest current, mA.
    pub milliamp: u16,
    /// 230Dh: largest lag, counts.
    pub lag: u16,
    /// 2510h to 2513h: meaning of the inputs. 1 is the home switch. This board has one input for each motor.
    pub inputs: [u16; 4],
    /// 2403h: 1 there is a brake.
    pub brake: u16,
    /// 2520h: meaning of the output, 4 is the brake.
    pub output: u16,
    /// 2404h, 2405h: time that the brake needs to open, and time that the motor holds while it shuts, ms.
    pub opens: u16,
    pub shuts: u16,
    /// 6060h.
    pub mode: i8,
    /// 60C2h.
    pub period: [i8; 2],
}

impl Table {
    pub const fn new() -> Self {
        Table {
            loop_kind: 2,
            counts: 4000,
            milliamp: 1000,
            lag: 4000,
            inputs: [1, 0, 0, 0],
            brake: 0,
            output: 4,
            opens: 100,
            shuts: 100,
            mode: 8,
            period: [4, -3],
        }
    }

    /// most: the largest current that the channel may give, A.
    fn setting(&self, most: f32) -> Setting {
        Setting {
            open: self.loop_kind == 1,
            peak: (self.milliamp as f32 * 0.001).min(most),
            counts: self.counts.max(crate::motor::POLES as u16) as i32,
            brake: self.brake != 0,
        }
    }
}

impl Default for Table {
    fn default() -> Self {
        Self::new()
    }
}

/// What the bridge and the brake of this motor do now.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Out {
    pub power: Power,
    pub brake: bool,
}

#[derive(Clone, Debug)]
pub struct Axis {
    pub table: Table,
    pub motor: Motor,
    pub state: State,
    pub error: u16,
    /// 6040h and 607Ah.
    pub control: u16,
    pub target: i32,
    last: u16,
    /// 24 V at the home switch.
    pub home: bool,
    brake: bool,
    time: u32,
    late: u32,
    heat: f32,
    place: i32,
}

impl Default for Axis {
    fn default() -> Self {
        Self::new()
    }
}

const fn ms(t: u32) -> u32 {
    t * (RATE / 1000)
}

impl Axis {
    pub const fn new() -> Self {
        Axis {
            table: Table::new(),
            motor: Motor::new(),
            state: State::Off,
            error: 0,
            control: 0,
            target: 0,
            last: 0,
            home: false,
            brake: false,
            time: 0,
            late: 0,
            heat: 0.0,
            place: 0,
        }
    }

    /// 6041h.
    pub fn status(&self, volts: bool) -> u16 {
        let base = 0x0200 | if volts { 0x10 } else { 0 };
        base | match self.state {
            State::Off => 0x40,
            State::Ready => 0x21,
            State::On | State::Starting | State::Closing => 0x23,
            State::Enabled => 0x1027,
            State::Fault => 0x08,
        }
    }

    /// 6064h.
    pub fn position(&self) -> i32 {
        self.place
    }

    /// 60FDh: bit 2 is the home switch.
    pub fn inputs(&self) -> u32 {
        if self.home && self.table.inputs[0] == 1 { 4 } else { 0 }
    }

    fn blame(&mut self, code: u16) {
        self.error = code;
        // counts may be lost: the motor has to learn its angle again
        self.motor.known &= !matches!(code, error::LAG | error::ENCODER | error::CURRENT | error::SHORT);
    }

    /// Bridge and brake off at once. The brake shuts within its own time.
    pub fn drop_dead(&mut self, code: u16) {
        self.blame(code);
        self.brake = false;
        self.motor.stop();
        self.state = State::Fault;
    }

    /// The brake shuts, the motor slows down and holds until it has shut.
    fn let_down(&mut self, code: u16) {
        self.blame(code);
        self.brake = false;
        self.motor.brake_down();
        self.time = 0;
        self.state = State::Closing;
    }

    /// The motor does not know its field, so it cannot hold. The brake shuts, and until it has shut the shorted motor slows the load down.
    fn lower(&mut self, code: u16) {
        if self.table.brake == 0 {
            return self.drop_dead(code);
        }
        self.blame(code);
        self.brake = false;
        self.motor.short();
        self.time = 0;
        self.state = State::Closing;
    }

    /// The network is gone.
    pub fn alone(&mut self) {
        match self.state {
            State::Enabled => self.let_down(error::NETWORK),
            State::Starting => self.drop_dead(error::NETWORK),
            _ => {}
        }
        self.control = 0;
    }

    /// Temperature or another reason that leaves time to set the load down.
    pub fn give_up(&mut self, code: u16) {
        match self.state {
            State::Enabled => self.let_down(code),
            State::Starting => self.drop_dead(code),
            _ => {}
        }
    }

    /// The supply of the motors has gone, or a stop has cut it. That is no fault: the axis waits for power.
    pub fn no_volts(&mut self) {
        if self.state != State::Fault && self.state != State::Off {
            self.motor.stop();
            self.brake = false;
            self.state = State::Off;
        }
    }

    /// The supply fades. That is no fault either: the brake shuts while the capacitors still feed the motor.
    pub fn let_go(&mut self) {
        match self.state {
            State::Enabled => self.shut(),
            State::Starting => self.no_volts(),
            _ => {}
        }
    }

    /// The next target has to be taken over now. fresh: the control program has sent one since the last time.
    pub fn sync(&mut self, fresh: bool) {
        if self.state == State::Enabled {
            self.motor.target(if fresh { Some(self.target) } else { None });
        }
    }

    /// Everything of one motor in one period of the bridges.
    pub fn fast(&mut self, mut s: Sense, volts: bool) -> Out {
        let set = self.table.setting(self.motor.guards.most);
        self.time = self.time.saturating_add(1);
        let has_brake = self.table.brake != 0;
        s.free = !has_brake || self.brake && self.time >= ms(self.table.opens as u32);
        let power = self.motor.fast(&s, &set);
        if power.on {
            self.guard(&s, &set);
        }
        self.place =
            if set.open { if self.motor.running() { self.motor.place(&set) } else { self.place } } else { s.count };
        self.step(&s, volts, has_brake);
        if self.state == State::Fault || self.state == State::Off {
            Out { power: Power::default(), brake: false }
        } else {
            Out { power, brake: self.brake }
        }
    }

    fn guard(&mut self, s: &Sense, set: &Setting) {
        if abs(s.a) > TOO_MUCH || abs(s.b) > TOO_MUCH {
            return self.drop_dead(error::CURRENT);
        }
        // the channel may take its largest current for one second, and 5 A for 1.7 s
        let i2 = s.a * s.a + s.b * s.b;
        self.heat = (self.heat + (i2 - STEADY * STEADY) / RATE as f32).max(0.0);
        let most = self.motor.guards.most;
        if self.heat > most * most - STEADY * STEADY {
            return self.give_up(error::CURRENT);
        }
        if self.motor.running() && !set.open && self.state == State::Enabled {
            self.late = if abs(self.motor.lag()) > self.table.lag as f32 { self.late + 1 } else { 0 };
            if self.late > ms(2) {
                self.let_down(error::LAG);
            }
        }
    }

    fn step(&mut self, s: &Sense, volts: bool, has_brake: bool) {
        let c = self.control;
        let rise = c & !self.last;
        self.last = c;
        let (off, ready, run) = (c & 0x06 != 0x06, c & 0x0F == 0x06, c & 0x0F == 0x0F);
        if let Some(t) = self.motor.trouble.filter(|_| self.state != State::Fault) {
            match t {
                Trouble::NoMotor => self.drop_dead(error::NO_MOTOR),
                Trouble::Jump => self.drop_dead(error::JUMP),
                Trouble::Silent | Trouble::Backwards | Trouble::Slipped => self.lower(error::ENCODER),
            }
        }
        match self.state {
            State::Fault => {
                if rise & 0x80 != 0 {
                    self.error = 0;
                    self.heat = 0.0;
                    self.late = 0;
                    self.motor.trouble = None;
                    self.state = State::Off;
                }
            }
            State::Off => {
                if volts && ready {
                    self.error = 0;
                    self.state = State::Ready;
                }
            }
            State::Ready => {
                if off || !volts {
                    self.state = State::Off;
                } else if c & 0x07 == 0x07 {
                    self.state = State::On;
                }
            }
            State::On => {
                if off || !volts {
                    self.state = State::Off;
                } else if ready {
                    self.state = State::Ready;
                } else if run {
                    self.motor.start(s);
                    self.time = 0;
                    self.late = 0;
                    self.state = State::Starting;
                }
            }
            State::Starting => {
                if !run {
                    return self.shut();
                }
                if has_brake && !self.brake && self.motor.holds() {
                    self.brake = true;
                    self.time = 0;
                }
                if self.motor.running() && (!has_brake || self.brake && self.time >= ms(self.table.opens as u32)) {
                    self.state = State::Enabled;
                }
            }
            State::Enabled => {
                if !run {
                    self.shut();
                }
            }
            State::Closing => {
                if self.time >= ms(if has_brake { self.table.shuts as u32 } else { 40 }) {
                    self.motor.stop();
                    self.state = if self.error != 0 {
                        State::Fault
                    } else if off || !volts {
                        State::Off
                    } else {
                        State::Ready
                    };
                }
            }
        }
    }

    fn shut(&mut self) {
        self.brake = false;
        self.time = 0;
        self.motor.brake_down();
        self.state = State::Closing;
    }
}
