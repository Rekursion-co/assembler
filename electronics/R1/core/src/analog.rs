//! Numbers from the converter to millivolts and microamperes, and back.

/// Full scale of the converter: 12 bits, sixteen conversions added up.
pub const FULL: u32 = 4095 * 16;
/// Ticks of the timer that makes the voltage for a current output.
pub const TICKS: u32 = 4096;
/// Shunt of a current input and of a current output in Ohm.
pub const SHUNT: u32 = 100;
/// Two resistors of 47 kOhm hang in parallel to the shunt of an input.
const DIVIDER: u32 = 94_000;
/// Above this current the shunt is taken out: somebody has put 24 V on the pin.
pub const TOO_MUCH: u32 = 25_000;

/// Correction of one channel, found on the test stand from two points. `gain` 32768 is 1.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Trim {
    pub gain: u16,
    pub zero: i16,
}

impl Trim {
    pub const NONE: Trim = Trim { gain: 32768, zero: 0 };

    pub fn apply(self, v: u32) -> u32 {
        let v = (v as i64 * i64::from(self.gain) + 16384) / 32768 + i64::from(self.zero);
        v.clamp(0, 65535) as u32
    }
}

/// Supply of the processor in mV, from the reading of its own reference. `made` is the number that the maker measured at 3000 mV with 12 bits.
pub fn supply(reading: u32, made: u16) -> u32 {
    (3000 * u32::from(made) * 16).checked_div(reading).map_or(3300, |mv| mv.clamp(2700, 3600))
}

/// Voltage at the plug in mV: the divider takes half.
pub fn millivolts(reading: u32, supply: u32) -> u32 {
    (2 * reading.min(FULL) * supply + FULL / 2) / FULL
}

/// Current in uA through the shunt for a voltage at the plug.
pub fn microamps(mv: u32) -> u32 {
    let milliohm = (u64::from(SHUNT) * u64::from(DIVIDER) * 1000 / u64::from(SHUNT + DIVIDER)) as u32;
    (u64::from(mv) * 1_000_000 / u64::from(milliohm)) as u32
}

/// The sensor on the board gives 4500 mV at 0 kPa and 500 mV at -100 kPa. The bought head gave 1000 mV at 0 and 5000 mV at -101 kPa: say the same.
pub fn like_vacuum_head(mv: u32) -> u32 {
    let below = 4500u32.saturating_sub(mv).min(4200); // 40 mV for each kPa below the air pressure
    1000 + below * 100 / 101
}

/// Ticks of the timer for a current in uA: the output drives its voltage over 100 Ohm.
pub fn ticks(ua: u32, supply: u32) -> u16 {
    let whole = supply * (1000 / SHUNT); // uA when the output of the timer is always high
    ((ua.min(25_000) * TICKS + whole / 2) / whole).min(TICKS) as u16
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn voltage_and_current() {
        assert_eq!(millivolts(FULL / 2, 3300), 3300);
        assert_eq!(millivolts(0, 3300), 0);
        assert!(microamps(1200).abs_diff(12_013) <= 2, "{}", microamps(1200));
        assert!(ticks(20_000, 3300).abs_diff((2000 * TICKS / 3300) as u16) <= 1, "{}", ticks(20_000, 3300));
        assert_eq!(ticks(0, 3300), 0);
    }

    #[test]
    fn supply_from_the_reference() {
        assert_eq!(supply(1650 * 16, 1650), 3000);
        assert_eq!(supply(1500 * 16, 1650), 3300);
        assert_eq!(supply(0, 1650), 3300);
    }

    #[test]
    fn vacuum_head() {
        assert_eq!(like_vacuum_head(4500), 1000);
        assert_eq!(like_vacuum_head(500), 1000 + 4000 * 100 / 101);
        assert_eq!(like_vacuum_head(5000), 1000);
    }

    #[test]
    fn trim() {
        assert_eq!(Trim::NONE.apply(12_345), 12_345);
        assert_eq!(Trim { gain: 33096, zero: -10 }.apply(10_000), 10_090);
    }
}
