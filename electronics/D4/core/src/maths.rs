//! The few functions that the core library of Rust does not have.

/// Sine and cosine of an angle in turns. The largest error is 2e-6.
pub fn sin_cos(turns: f32) -> (f32, f32) {
    let t = turns - floor(turns); // 0 to 1
    let quarter = (t * 4.0 + 0.5) as i32; // nearest quarter
    let x = (t - quarter as f32 * 0.25) * core::f32::consts::TAU; // -pi/4 to pi/4
    let q = x * x;
    let s = x * (1.0 + q * (-0.166_666_67 + q * (0.008_333_33 - q * 0.000_198_4)));
    let c = 1.0 + q * (-0.5 + q * (0.041_666_67 + q * (-0.001_388_89 + q * 0.000_024_8)));
    match quarter & 3 {
        0 => (s, c),
        1 => (c, -s),
        2 => (-s, -c),
        _ => (-c, s),
    }
}

pub fn floor(x: f32) -> f32 {
    let i = x as i32 as f32;
    if i > x { i - 1.0 } else { i }
}

pub fn abs(x: f32) -> f32 {
    if x < 0.0 { -x } else { x }
}

/// Root by the start value of the well-known bit trick and three steps of Newton.
pub fn sqrt(x: f32) -> f32 {
    if x <= 0.0 {
        return 0.0;
    }
    let mut r = f32::from_bits((x.to_bits() >> 1) + 0x1fbd_1df5);
    for _ in 0..3 {
        r = 0.5 * (r + x / r);
    }
    r
}

pub fn within(x: f32, limit: f32) -> f32 {
    x.clamp(-limit, limit)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn same_as_the_library() {
        for i in -4000..4000 {
            let t = i as f32 * 0.001_37;
            let (s, c) = sin_cos(t);
            let a = t as f64 * core::f64::consts::TAU;
            assert!((s as f64 - a.sin()).abs() < 5e-6 && (c as f64 - a.cos()).abs() < 5e-6, "{t}: {s} {c}");
        }
        for x in [1e-6f32, 0.3, 1.0, 2.0, 48.0, 1e6] {
            assert!((sqrt(x) / x.sqrt() - 1.0).abs() < 1e-5, "{x}");
        }
        assert_eq!((floor(-0.5), floor(2.7), sqrt(-1.0)), (-1.0, 2.0, 0.0));
    }
}
