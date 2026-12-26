//! The magnetic curves of the steels, and the loss of electrical steel.

use super::MU0;

/// Points of field in A/m and flux density in T, with the slope of a curve through them that never falls.
#[derive(Debug, PartialEq)]
pub struct Grade {
    points: Vec<(f64, f64)>,
    slopes: Vec<f64>,
}

/// Electrical steel 0.35 mm, grade M270-35A. The upper points are the lowest values that EN 10106 guarantees (1.49 T at
/// 2,500, 1.60 T at 5,000, 1.70 T at 10,000 A/m), the lower ones are usual for the grade.
pub const SHEET: [(f64, f64); 16] = [
    (0.0, 0.0),
    (20.0, 0.06),
    (40.0, 0.30),
    (60.0, 0.60),
    (90.0, 0.88),
    (130.0, 1.06),
    (200.0, 1.18),
    (350.0, 1.27),
    (700.0, 1.36),
    (1400.0, 1.43),
    (2500.0, 1.49),
    (5000.0, 1.60),
    (10000.0, 1.70),
    (20000.0, 1.83),
    (40000.0, 1.96),
    (90000.0, 2.10),
];

/// Cobalt iron (Vacoflux 50), usual values. Only for the comparison with a motor that others built and measured.
pub const COBALT: [(f64, f64); 11] = [
    (0.0, 0.0),
    (50.0, 0.30),
    (80.0, 1.00),
    (150.0, 1.60),
    (300.0, 1.90),
    (800.0, 2.12),
    (1600.0, 2.20),
    (4000.0, 2.27),
    (8000.0, 2.30),
    (16000.0, 2.34),
    (80000.0, 2.44),
];

impl Grade {
    /// Slopes after Fritsch and Carlson: a curve without corners, which Newton needs.
    pub fn new(points: &[(f64, f64)]) -> Grade {
        let n = points.len();
        let d = |i: usize| (points[i + 1].1 - points[i].1) / (points[i + 1].0 - points[i].0);
        let slope = |i| match i {
            0 => d(0),
            _ if i == n - 1 => MU0,
            _ => 2.0 / (1.0 / d(i - 1) + 1.0 / d(i)),
        };
        Grade { points: points.to_vec(), slopes: (0..n).map(slope).collect() }
    }

    pub fn points(&self) -> &[(f64, f64)] {
        &self.points
    }

    /// Flux density in T and its slope at the field h in A/m. Odd in h. Beyond the last point the steel adds nothing.
    pub fn b(&self, h: f64) -> (f64, f64) {
        let a = h.abs();
        let last = self.points[self.points.len() - 1];
        if a >= last.0 {
            return ((last.1 + MU0 * (a - last.0)).copysign(h), MU0);
        }
        let i = self.points.partition_point(|p| p.0 <= a);
        let (p, q) = (self.points[i - 1], self.points[i]);
        let w = q.0 - p.0;
        let t = (a - p.0) / w;
        let (d0, d1) = (self.slopes[i - 1] * w, self.slopes[i] * w);
        let rise = q.1 - p.1;
        let (c2, c3) = (3.0 * rise - 2.0 * d0 - d1, d0 + d1 - 2.0 * rise);
        ((p.1 + t * (d0 + t * (c2 + t * c3))).copysign(h), (d0 + t * (2.0 * c2 + 3.0 * t * c3)) / w)
    }
}

/// Iron loss in W/kg for a sine of peak `b` T at `f` Hz: hysteresis, eddy currents in the sheet and the rest.
/// Hysteresis and rest are fitted to the table of M270-35A in Cogent, Electrical Steel Non Oriented Fully Processed, from
/// 50 to 1,000 Hz. All of it is scaled to 2.7 W/kg at 1.5 T and 50 Hz, which the grade guarantees, not the usual 2.47.
pub fn loss(b: f64, f: f64) -> f64 {
    let (thick, ohm_m, density) = (0.35e-3f64, 0.52e-6, 7650.0);
    let raw = |b: f64, f: f64| {
        let still = 0.01474 * f * b.powf(1.35 + 0.8 * b);
        let eddy = (std::f64::consts::PI * f * b * thick).powi(2) / (6.0 * ohm_m * density);
        still + eddy + 4.13e-4 * (b * f).powf(1.5)
    };
    raw(b, f) * 2.7 / raw(1.5, 50.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn goes_through_the_guaranteed_points() {
        for (h, t) in [(2500.0, 1.49), (5000.0, 1.60), (10000.0, 1.70)] {
            let g = Grade::new(&SHEET);
            assert!((g.b(h).0 - t).abs() < 1e-9 && (g.b(-h).0 + t).abs() < 1e-9);
        }
    }

    #[test]
    fn loses_what_the_maker_measured() {
        assert!((loss(1.5, 50.0) - 2.7).abs() < 1e-9);
        // T, Hz and W/kg of the maker's table. The model may lose more than this, but hardly less
        let table = [(1.0, 50.0, 1.01), (1.0, 100.0, 2.51), (1.0, 200.0, 6.30), (0.5, 400.0, 4.94), (1.0, 400.0, 17.3)];
        for (b, f, want) in table.into_iter().chain([(1.5, 400.0, 41.8), (0.5, 1000.0, 18.9), (1.0, 1000.0, 73.0)]) {
            let part = loss(b, f) / want;
            assert!((0.97..1.2).contains(&part), "{b} T, {f} Hz: {part}");
        }
    }
}
