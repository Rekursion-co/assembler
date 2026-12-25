//! Draws the solder curve of the simulated oven as an SVG file for the guide.

use crate::physics::recipe::Run;

const WIDE: f64 = 860.0;
const HIGH: f64 = 440.0;
const LEFT: f64 = 56.0;
const RIGHT: f64 = 836.0;
const TOP: f64 = 96.0;
const BOTTOM: f64 = 392.0;
const HOTTEST: f64 = 300.0; // °C at the upper edge
const MELTS: f64 = 217.0; // °C, SAC305
const INK: &str = "#191919";
const GREY: &str = "#666666";
/// Column of the trace, colour and name of each line.
const LINES: [(usize, &str, &str); 3] =
    [(1, "#257de0", "Air"), (2, "#f47230", "Board, warmest place"), (3, "#00b894", "Board, coldest place")];

/// One picture, from the first second until the board is cool enough to touch the tray.
pub fn solder_curve(run: &Run) -> String {
    let all = &run.oven.trace;
    let peak = (0..all.len()).max_by(|&a, &b| all[a][3].total_cmp(&all[b][3])).unwrap_or(0);
    let end = (peak..all.len()).find(|&i| all[i][2] < 100.0).unwrap_or(all.len());
    let rows = &all[..end];
    let last = rows.last().map_or(60.0, |r| r[0]);
    let x = |t: f64| LEFT + (RIGHT - LEFT) * t / last;
    let y = |c: f64| BOTTOM - (BOTTOM - TOP) * c / HOTTEST;
    let text = |x: f64, y: f64, size: u32, fill: &str, anchor: &str, words: &str| {
        format!(
            "<text x=\"{x:.1}\" y=\"{y:.1}\" font-size=\"{size}\" fill=\"{fill}\" text-anchor=\"{anchor}\">{words}</text>\n"
        )
    };
    let mut out = format!(
        "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 {WIDE} {HIGH}\" font-family=\"system-ui, Segoe UI, Helvetica, Arial, sans-serif\" role=\"img\">\n\
         <title>Simulated solder curve: air and board in the oven of N09</title>\n\
         <rect width=\"{WIDE}\" height=\"{HIGH}\" rx=\"8\" fill=\"#ffffff\"/>\n"
    );
    out += &text(
        24.0,
        32.0,
        17,
        INK,
        "start",
        "The board follows the air late, and it must still melt the solder everywhere",
    );
    out += &text(
        24.0,
        53.0,
        13,
        GREY,
        "start",
        "Simulated oven of N09 with likely values. No real oven has been measured. °C over minutes",
    );
    let mut at = 24.0;
    for (_, colour, name) in LINES {
        out += &format!(
            "<line x1=\"{at}\" y1=\"74\" x2=\"{}\" y2=\"74\" stroke=\"{colour}\" stroke-width=\"2\" stroke-linecap=\"round\"/>\n",
            at + 18.0
        );
        out += &text(at + 25.0, 78.5, 13, INK, "start", name);
        at += 52.0 + 7.2 * name.len() as f64;
    }
    for c in (0..=300).step_by(50) {
        let h = y(c as f64);
        out += &format!("<line x1=\"{LEFT}\" y1=\"{h:.1}\" x2=\"{RIGHT}\" y2=\"{h:.1}\" stroke=\"#e6e6e6\"/>\n");
        out += &text(LEFT - 8.0, h + 4.0, 12, GREY, "end", &c.to_string());
    }
    for m in 0..=(last / 60.0) as u32 {
        out += &text(x(60.0 * m as f64), BOTTOM + 20.0, 12, GREY, "middle", &m.to_string());
    }
    let h = y(MELTS);
    out += &format!(
        "<line x1=\"{LEFT}\" y1=\"{h:.1}\" x2=\"{RIGHT}\" y2=\"{h:.1}\" stroke=\"{GREY}\" stroke-width=\"1.5\" stroke-dasharray=\"6 4\"/>\n"
    );
    out += &text(LEFT + 6.0, h - 7.0, 12, INK, "start", "Solder melts at 217 °C");
    for (k, colour, _) in LINES {
        let points: Vec<String> = rows.iter().step_by(2).map(|r| format!("{:.1},{:.1}", x(r[0]), y(r[k]))).collect();
        out += &format!(
            "<polyline points=\"{}\" fill=\"none\" stroke=\"{colour}\" stroke-width=\"2\" stroke-linejoin=\"round\" stroke-linecap=\"round\"/>\n",
            points.join(" ")
        );
    }
    out + "</svg>\n"
}
