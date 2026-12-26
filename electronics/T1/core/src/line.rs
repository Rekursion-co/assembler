//! Finds the picture of the lit line on the image chip.

use crate::{EXPOSURE, PIXELS};

/// Parts of a pixel in the place of a line.
pub const FINE: i32 = 4096;
/// Steps of the converter: below that a line is not told from noise.
const LEAST: i32 = 60;
/// Above that a pixel may be full, counted from the zero of the chip: the worst one is full at 1.1 V, 1365 steps of 3.3 V / 4096.
const FULL: u16 = 1200;
/// Height that the exposure aims at: 0.64 V.
const AIM: i32 = 800;
/// A line covers 25 to 70 pixels at a quarter of its height, more at the ends of the range than in the middle. Wider ones come from an edge or a shine.
const WIDEST: usize = 90;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Line {
    /// Middle of the line in 1/4096 pixel.
    pub place: i32,
    pub height: i32,
    /// Pixels above a quarter of the height.
    pub wide: usize,
    /// The brightest pixel with all other light in it.
    pub top: u16,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Miss {
    /// Too little light comes back.
    Dark,
    /// A pixel is full.
    Bright,
    /// Wider than a line can be.
    Wide,
    /// A second line of more than half the height: a mirror, an edge or a scratch.
    Two,
}

/// `picture` is light minus dark, `top` the brightest pixel of the light picture.
pub fn find(picture: &[i16; PIXELS], top: u16) -> Result<Line, Miss> {
    // the sum of four neighbours, so that one noisy pixel does not win
    let four = |i: usize| picture[i..i + 4].iter().map(|v| i32::from(*v)).sum::<i32>();
    let best = |from: usize, to: usize| {
        let (mut at, mut most) = (from, i32::MIN);
        if to < from + 4 {
            return (at, 0);
        }
        let mut s = four(from);
        for i in from..=to - 4 {
            if i > from {
                s += i32::from(picture[i + 3]) - i32::from(picture[i - 1]);
            }
            if s > most {
                (at, most) = (i, s);
            }
        }
        (at, most / 4)
    };
    if top >= FULL {
        return Err(Miss::Bright);
    }
    let (at, height) = best(0, PIXELS);
    // light of a lamp that swings is not the same in both pictures: what all pixels far from the line have in common comes off
    let (before, after) = (at.saturating_sub(WIDEST), (at + WIDEST).min(PIXELS));
    let far = picture[..before].iter().chain(&picture[after..]);
    let ground = far.map(|v| i32::from(*v)).sum::<i32>() / (before + PIXELS - after) as i32;
    let height = height - ground;
    if height < LEAST {
        return Err(Miss::Dark);
    }
    let limit = ground + height / 4;
    let under = |i: usize| i32::from(picture[i]) < limit;
    // to both sides until two neighbours lie under the limit
    let mut a = at + 1;
    while a > 1 && !(under(a - 1) && under(a - 2)) {
        a -= 1;
    }
    let mut b = at + 2;
    while b < PIXELS - 2 && !(under(b + 1) && under(b + 2)) {
        b += 1;
    }
    if a <= 1 || b >= PIXELS - 2 {
        return Err(Miss::Dark); // the line leaves the chip
    }
    let wide = b - a + 1;
    if wide > WIDEST {
        return Err(Miss::Wide);
    }
    let (_, left) = best(0, a.saturating_sub(8));
    let (_, right) = best((b + 8).min(PIXELS), PIXELS);
    if (left.max(right) - ground) * 2 > height {
        return Err(Miss::Two);
    }
    let (mut sum, mut turn) = (0i64, 0i64);
    for (i, v) in picture[a..=b].iter().enumerate() {
        let w = i64::from(i32::from(*v) - limit).max(0);
        sum += w;
        turn += w * i as i64;
    }
    let part = i64::from(FINE);
    Ok(Line { place: a as i32 * FINE + ((turn * part + sum / 2) / sum) as i32, height, wide, top })
}

/// The next exposure: aims at half of a full pixel, at most four times longer or shorter than now. In much other light the line gets less,
/// so that no pixel is full.
pub fn exposure(now: u32, got: &Result<Line, Miss>) -> u32 {
    let next = match got {
        Ok(l) => {
            // a quarter more than the aim is still left alone, and noise comes on top
            let room = i32::from(FULL - 340) * l.height / i32::from(l.top.max(1));
            let aim = AIM.min(room);
            if (aim * 3 / 4..aim * 5 / 4).contains(&l.height) {
                now // small changes would only add noise
            } else {
                let next = u64::from(now) * u64::from(aim.max(1) as u32) / u64::from(l.height as u32);
                (next as u32).clamp(now / 4, now * 4)
            }
        }
        Err(Miss::Bright) => now / 2,
        Err(Miss::Dark) => now * 3,
        Err(_) => now,
    };
    next.clamp(EXPOSURE.0, EXPOSURE.1)
}
