//! Reads the files for a board maker and finds out which copper hangs together. Draws every layer in squares of 0.05 mm.
//!
//! It knows only what our own files use: round and rectangular apertures, straight lines and areas without holes, all dark.

use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use crate::table::{Design, num, re};

const STEP: f64 = 0.05;

/// One row of one layer: from, to (not included), number of the piece.
type Runs = Vec<(i32, i32, usize)>;

pub struct Copper {
    layers: Vec<Vec<Runs>>,
    root: Vec<usize>,
    size: (f64, f64),
}

struct Picture {
    wide: i32,
    high: i32,
    dots: Vec<bool>,
    middle: (f64, f64),
}

impl Picture {
    fn row(&mut self, j: i32, from: f64, to: f64) {
        let (a, b) = ((from - 0.5).ceil().max(0.0) as i32, (to - 0.5).floor().min(self.wide as f64 - 1.0) as i32);
        if (0..self.high).contains(&j) && a <= b {
            let k = (j * self.wide) as usize;
            self.dots[k + a as usize..=k + b as usize].fill(true);
        }
    }

    fn rows(&self, low: f64, top: f64) -> std::ops::RangeInclusive<i32> {
        (low - 0.5).ceil() as i32..=(top - 0.5).floor() as i32
    }

    /// Everything inside the corners.
    fn area(&mut self, p: &[(f64, f64)]) {
        let y = p.iter().map(|q| q.1);
        for j in self.rows(y.clone().fold(f64::MAX, f64::min), y.fold(f64::MIN, f64::max)) {
            let at = j as f64 + 0.5;
            let mut cuts: Vec<f64> = (0..p.len())
                .map(|i| (p[i], p[(i + 1) % p.len()]))
                .filter(|(a, b)| (a.1 <= at) != (b.1 <= at))
                .map(|(a, b)| a.0 + (at - a.1) / (b.1 - a.1) * (b.0 - a.0))
                .collect();
            cuts.sort_by(f64::total_cmp);
            cuts.chunks_exact(2).for_each(|c| self.row(j, c[0], c[1]));
        }
    }

    /// A line with round ends, drawn as circles and the box between them.
    fn line(&mut self, a: (f64, f64), b: (f64, f64), r: f64) {
        for c in [a, b] {
            for j in self.rows(c.1 - r, c.1 + r) {
                let h = (r * r - (j as f64 + 0.5 - c.1).powi(2)).max(0.0).sqrt();
                self.row(j, c.0 - h, c.0 + h);
            }
        }
        let (dx, dy) = (b.0 - a.0, b.1 - a.1);
        let long = dx.hypot(dy);
        if long > 1e-9 {
            let (u, v) = (-dy / long * r, dx / long * r);
            self.area(&[(a.0 + u, a.1 + v), (b.0 + u, b.1 + v), (b.0 - u, b.1 - v), (a.0 - u, a.1 - v)]);
        }
    }

    fn draw(&mut self, text: &str) {
        let scale = |v: f64, m: f64| (v / 1e6 + m) / STEP;
        let mut tools: HashMap<&str, (char, f64, f64)> = HashMap::new();
        let mut tool = ('C', 0.0, 0.0);
        let mut at = (0.0, 0.0);
        let mut corners: Option<Vec<(f64, f64)>> = None;
        let place = re(r"^X(-?\d+)Y(-?\d+)D0([123])\*$");
        let shape = re(r"^%ADD(\d+)([CR]),([\d.]+)(?:X([\d.]+))?\*%$");
        for l in text.lines() {
            if let Some(c) = place.captures(l) {
                let p = (scale(num(&c[1]), self.middle.0), scale(num(&c[2]), self.middle.1));
                match (&c[3], &mut corners) {
                    ("1", Some(v)) => v.push(p),
                    ("2", Some(v)) => *v = vec![p],
                    ("1", None) => self.line(at, p, tool.1 / 2.0 / STEP),
                    ("3", _) if tool.0 == 'C' => self.line(p, p, tool.1 / 2.0 / STEP),
                    ("3", _) => {
                        let (w, h) = (tool.1 / 2.0 / STEP, tool.2 / 2.0 / STEP);
                        self.area(&[(p.0 - w, p.1 - h), (p.0 + w, p.1 - h), (p.0 + w, p.1 + h), (p.0 - w, p.1 + h)]);
                    }
                    _ => {}
                }
                at = p;
            } else if let Some(c) = shape.captures(l) {
                let part = |i: usize| c.get(i).map_or("", |m| m.as_str());
                tools.insert(part(1), (part(2).chars().next().unwrap(), num(part(3)), num(part(4))));
            } else if l == "G36*" {
                corners = Some(vec![]);
            } else if l == "G37*" {
                corners.take().iter().for_each(|v| self.area(v));
            } else if let Some(t) = l.strip_prefix('D').and_then(|t| tools.get(t.trim_end_matches('*'))) {
                tool = *t;
            } else {
                let known = ["%T", "%FSLAX46Y46*%", "%MOMM*%", "%LPD*%", "G01*", "M02*"];
                assert!(known.iter().any(|k| l.starts_with(k)), "this reader does not know {l}");
            }
        }
    }
}

fn top(root: &mut [usize], mut i: usize) -> usize {
    while root[i] != i {
        root[i] = root[root[i]];
        i = root[i];
    }
    i
}

fn join(root: &mut [usize], a: usize, b: usize) {
    let (a, b) = (top(root, a), top(root, b));
    root[a] = b;
}

impl Copper {
    /// Copper layers from top to bottom, plated holes as (x, y) in mm from the middle.
    pub fn new(files: &[String], holes: &[(f64, f64)], size: (f64, f64)) -> Copper {
        let (wide, high) = ((size.0 / STEP).round() as i32, (size.1 / STEP).round() as i32);
        let mut root = vec![];
        let mut layers = vec![];
        for text in files {
            let dots = vec![false; (wide * high) as usize];
            let mut p = Picture { wide, high, dots, middle: (size.0 / 2.0, size.1 / 2.0) };
            p.draw(text);
            let mut rows: Vec<Runs> = vec![];
            for line in p.dots.chunks_exact(wide as usize) {
                let mut now: Runs = vec![];
                let mut i = 0;
                while i < line.len() {
                    if !line[i] {
                        i += 1;
                        continue;
                    }
                    let from = i;
                    i += line[i..].iter().take_while(|d| **d).count();
                    let id = root.len();
                    root.push(id);
                    if let Some(below) = rows.last() {
                        let k = below.partition_point(|r| r.1 <= from as i32);
                        below[k..].iter().take_while(|r| r.0 < i as i32).for_each(|r| join(&mut root, id, r.2));
                    }
                    now.push((from as i32, i as i32, id));
                }
                rows.push(now);
            }
            layers.push(rows);
        }
        let mut out = Copper { layers, root, size };
        for h in holes {
            let mine: Vec<usize> = (0..files.len()).filter_map(|q| out.run(q, h.0, h.1)).collect();
            mine.windows(2).for_each(|w| join(&mut out.root, w[0], w[1]));
        }
        for i in 0..out.root.len() {
            out.root[i] = top(&mut out.root, i);
        }
        out
    }

    fn run(&self, layer: usize, x: f64, y: f64) -> Option<usize> {
        let (i, j) = (((x + self.size.0 / 2.0) / STEP) as i32, ((y + self.size.1 / 2.0) / STEP) as usize);
        self.layers[layer].get(j)?.iter().find(|r| (r.0..r.1).contains(&i)).map(|r| r.2)
    }

    /// The piece of copper at a place, none if there is no copper.
    pub fn piece(&self, layer: usize, x: f64, y: f64) -> Option<usize> {
        self.run(layer, x, y).map(|i| self.root[i])
    }
}

/// Copper and holes in the folder made/ of a board. Read once.
pub fn read(d: &Design, folder: &str, layers: &[&str], size: (f64, f64)) -> Arc<Copper> {
    static KNOWN: Mutex<Option<HashMap<PathBuf, Arc<Copper>>>> = Mutex::new(None);
    let key = d.path(folder);
    let mut known = KNOWN.lock().unwrap();
    let known = known.get_or_insert_with(HashMap::new);
    known
        .entry(key)
        .or_insert_with(|| {
            let files: Vec<String> = layers.iter().map(|l| d.text(&format!("{folder}/{l}.gbr"))).collect();
            let mut plated = false;
            let mut holes = vec![];
            for l in d.text(&format!("{folder}/holes.drl")).lines() {
                match l {
                    "T1" => plated = true, // 0.3 mm
                    "T2" => plated = false,
                    _ => {}
                }
                if let Some(c) = re(r"^X(-?[\d.]+)Y(-?[\d.]+)$").captures(l).filter(|_| plated) {
                    holes.push((num(&c[1]), num(&c[2])));
                }
            }
            Arc::new(Copper::new(&files, &holes, size))
        })
        .clone()
}

#[cfg(test)]
mod tests {
    use super::*;

    const HEAD: &str = "%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,0.4*%\n%ADD11R,1.0X0.5*%\n%LPD*%\nG01*\n";

    #[test]
    fn a_track_joins_two_pads_and_a_gap_parts_them() {
        let pads = "D11*\nX-3000000Y0D03*\nX3000000Y0D03*\nD10*\n";
        let whole = format!("{HEAD}{pads}X-3000000Y0D02*\nX3000000Y1000000D01*\nX3000000Y0D01*\nM02*\n");
        let split = format!("{HEAD}{pads}X-3000000Y0D02*\nX2000000Y0D01*\nM02*\n");
        let see = |t: &str| {
            let c = Copper::new(&[t.into()], &[], (10.0, 10.0));
            (c.piece(0, -3.0, 0.0), c.piece(0, 3.0, 0.0), c.piece(0, 0.0, 4.0))
        };
        let (a, b, none) = see(&whole);
        assert!(a.is_some() && a == b && none.is_none());
        let (a, b, _) = see(&split);
        assert!(a.is_some() && b.is_some() && a != b);
    }

    #[test]
    fn a_hole_joins_two_layers() {
        let square = "G36*\nX-1000000Y-1000000D02*\nX1000000Y-1000000D01*\nX1000000Y1000000D01*\nX-1000000Y1000000D01*\nX-1000000Y-1000000D01*\nG37*\n";
        let t = format!("{HEAD}{square}M02*\n");
        let two = [t.clone(), t];
        let c = Copper::new(&two, &[], (10.0, 10.0));
        assert_ne!(c.piece(0, 0.0, 0.0), c.piece(1, 0.0, 0.0));
        let c = Copper::new(&two, &[(0.5, 0.5)], (10.0, 10.0));
        assert_eq!(c.piece(0, 0.0, 0.0), c.piece(1, 0.0, 0.0));
    }
}
