//! Is every part held, and are bought parts held the way their maker says?

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};

use serde_json::Value;

use super::Answer;
use super::bodies::{self, Part, bare};
use super::motion::P3;
use crate::table::{Design, Row, Rows, array, floats, re, text};

/// These carry nothing.
const SOFT: [&str; 6] = ["contact land", "plain slide", "work rests here", "workpiece", "rests", "moving contact"];
/// These hold also when the two parts belong to different groups.
const ACROSS: [&str; 4] = ["ball bearing", "shaft fit", "screw", "probe seat"];

/// Things that are joined, by name. Whatever is tied together has the same root.
#[derive(Default, Clone)]
pub(super) struct Ties {
    up: HashMap<String, String>,
}

impl Ties {
    pub(super) fn root(&self, x: &str) -> String {
        let mut x = x;
        while let Some(y) = self.up.get(x) {
            x = y;
        }
        x.to_string()
    }

    pub(super) fn tie(&mut self, a: &str, b: &str) {
        let (a, b) = (self.root(a), self.root(b));
        if a != b {
            self.up.insert(a, b);
        }
    }
}

/// Free space between two parts, by their boxes.
fn gap(a: &Part, b: &Part) -> f64 {
    let one = |k: usize| (a.centre[k] - b.centre[k]).abs() - (a.size[k] + b.size[k]) / 2.0;
    (0..3).map(one).fold(f64::NEG_INFINITY, f64::max)
}

struct Lists {
    fixings: Rows,
    glued: Rows,
    brackets: Rows,
    holders: Rows,
    slides: std::sync::Arc<Value>,
    units: Vec<Value>,
    unit_holes: Vec<Row>,
    known: HashSet<(String, String)>,
    bolted: Rows,
}

/// Goes from part to part over the joints that really exist: screws, welds and glue, the screws of the brackets, of the small slides and
/// of the units. Finds every part that is not connected to the sole plate or, if it moves, to a rail, a carriage, a slider or a shaft.
pub fn held(d: &Design) -> Answer {
    let machines = bodies::machines(d);
    let gone = bodies::replaced(d, &machines);
    let holes = |f: &str| d.rows_if(f).map_or(vec![], |t| t.to_vec());
    let old = holes("inputs/oldholes.csv").into_iter().filter(|r| !r["unit"].is_empty());
    let l = Lists {
        fixings: d.rows("Stages/fixings.csv"),
        glued: d.rows("Stages/glued.csv"),
        brackets: d.rows("Stages/adapters.csv"),
        holders: d.rows("Holders/holders.csv"),
        slides: d.json("Slides/plan.json"),
        units: bodies::units(d),
        unit_holes: ["Units/units_holes.csv", "Units/feeds_holes.csv"]
            .iter()
            .flat_map(|f| holes(f))
            .chain(old)
            .collect(),
        known: d.rows("inputs/held.csv").iter().map(|r| (r["machine"].into(), r["part"].into())).collect(),
        bolted: d.rows("inputs/bolted.csv"),
    };
    let (mut bad, mut n) = (vec![], 0);
    for m in &machines {
        let (looked, loose) = loose(d, &l, m, gone.get(&m.name).unwrap_or(&HashSet::new()));
        n += looked;
        bad.extend(loose);
    }
    let (bodies, bare) = without_screws(d, &l);
    bad.extend(bare);
    Answer { bad, seen: format!("{n} parts, {bodies} rails, carriages and nuts") }
}

fn loose(d: &Design, l: &Lists, m: &bodies::Machine, gone: &HashSet<String>) -> (usize, Vec<String>) {
    let mine = |r: &&Row| r["machine"] == *m.name;
    let of_machine = |e: &&Value| text(&e["machine"]) == m.name;
    let by_id: HashMap<&str, &Part> = m.parts.iter().map(|p| (p.id.as_str(), p)).collect();
    let mut named: HashMap<&str, Vec<&Part>> = HashMap::new();
    m.parts.iter().filter(|p| !gone.contains(&p.id)).for_each(|p| named.entry(&p.name).or_default().push(p));
    let parts = |name: &str| named.get(name).cloned().unwrap_or_default();
    let node = |p: &Part| format!("p{}", p.id);

    let slides: Vec<&Value> = array(&l.slides).iter().filter(of_machine).collect();
    let on_slides: HashSet<&str> = slides.iter().map(|e| text(&e["item"])).collect();
    let mut away: HashSet<String> = on_slides.iter().map(|s| s.to_string()).collect();
    let own = d.json("Slides/own.json");
    for e in array(&own).iter().filter(of_machine) {
        away.extend(array(&e["replaces"]).iter().map(|r| text(r).to_string()));
    }
    let away = |p: &Part| away.contains(&p.name) || away.contains(&bare(&p.name));
    let units: Vec<&Value> = l.units.iter().filter(of_machine).collect();
    let mut pieces: HashMap<String, String> = HashMap::new();
    for e in &units {
        for b in array(&e["boxes"]) {
            let (unit, piece) = (text(&e["name"]), text(&b["name"]));
            pieces.insert(format!("{unit} {piece}"), format!("U {unit} {}", text(&b["group"])));
        }
    }
    // what a name in the lists of the brackets stands for
    let raw = |name: &str| -> Vec<String> {
        let with = re(r" with (J\d+)$");
        let mut out: Vec<String> = with.captures(name).map(|c| c[1].to_string()).into_iter().collect();
        for x in with.replace(name, "").split('+') {
            match named.get(x) {
                Some(p) => out.extend(p.iter().map(|p| node(p))),
                None if on_slides.contains(x) => out.push(format!("S {x}")),
                None => out.push(x.to_string()),
            }
        }
        out
    };
    let nodes =
        |name: &str| -> Vec<String> { raw(name).into_iter().map(|x| pieces.get(&x).cloned().unwrap_or(x)).collect() };

    let mut t = Ties::default();
    let mut anchor: HashSet<String> = HashSet::new(); // rails, carriages, sliders and shafts: they are held by their drive
    let mut held: HashSet<String> = HashSet::new();
    let mut touches: HashMap<&str, BTreeSet<String>> = HashMap::new();
    let joints = d.rows(&format!("Machines/{}/joints.csv", m.name));
    for j in joints.iter() {
        let (Some(a), Some(b)) = (by_id.get(&j["part_a"]), by_id.get(&j["part_b"])) else { continue };
        if [a, b].iter().any(|p| gone.contains(&p.id) || away(p)) {
            continue;
        }
        let kind = &j["type"];
        if !SOFT.contains(&kind) && (a.group == b.group || ACROSS.contains(&kind)) {
            t.tie(&node(a), &node(b));
        } else {
            touches.entry(&a.id).or_default().insert(format!("{} ({kind})", b.name));
            touches.entry(&b.id).or_default().insert(format!("{} ({kind})", a.name));
        }
    }
    let every = |t: &mut Ties, a: &str, b: &str| {
        for x in nodes(a) {
            nodes(b).iter().for_each(|y| t.tie(&x, y));
        }
    };
    let drive = re(
        r"^(carriage|nut|unit|rail|rack|fixed block|free block|belt clamp|pulley block|motor|cross shaft|line shaft)\b.* of ",
    );
    for r in l.fixings.iter().filter(mine) {
        every(&mut t, &r["clear_part"], &r["thread_part"]);
        anchor
            .extend([&r["clear_part"], &r["thread_part"]].iter().filter(|x| drive.is_match(x)).map(|x| x.to_string()));
    }
    for r in l.glued.iter().filter(mine) {
        every(&mut t, &r["part_a"], &r["part_b"]);
        anchor.extend([&r["part_a"], &r["part_b"]].iter().filter(|x| x.contains(" of ")).map(|x| x.to_string()));
    }
    for pair in array(&d.json("Stages/one_piece.json")) {
        t.tie(text(&pair[0]), text(&pair[1]));
    }
    for r in d.rows(&format!("Machines/{}/parts.csv", m.name)).iter() {
        let ids: Vec<&str> = r["ids"].split_whitespace().collect(); // one solid part
        ids.iter().skip(1).for_each(|i| t.tie(&format!("p{}", ids[0]), &format!("p{i}")));
    }
    for r in d.rows("data/welds.csv").iter().filter(mine) {
        t.tie(&format!("p{}", &r["id_a"]), &format!("p{}", &r["id_b"]));
    }
    // holes that the part already has, or a carriage straight on it
    for r in l.brackets.iter().filter(mine).filter(|r| !r["to"].is_empty()) {
        if ["planned holes", "bolts straight on"].contains(&&r["joint"]) {
            let a = if r["no"].is_empty() { format!("{} of {}", &r["role"], &r["item"]) } else { r["no"].to_string() };
            raw(&r["to"]).iter().for_each(|b| t.tie(&a, b));
            anchor.insert(format!("carriage of {}", &r["item"]));
        }
    }
    // a printed or milled holder between a bought item and its host
    for r in l.holders.iter().filter(mine) {
        let hold = format!("HOLD {}", &r["item"]);
        let mut a = parts(&r["item"]);
        if a.is_empty() {
            let same = |p: &&Part| bare(&p.name) == bare(&r["item"]) && !gone.contains(&p.id);
            a = m.parts.iter().filter(same).collect();
        }
        a.iter().for_each(|p| t.tie(&node(p), &hold));
        if &r["holder"] != "in" || !["", "0"].contains(&&r["screws"]) {
            held.insert(hold);
        }
    }
    for e in &slides {
        let slide = format!("S {}", text(&e["item"]));
        anchor.insert(slide.clone());
        for x in array(&e["fix"]) {
            let to = text(&x["to"]);
            parts(to).iter().for_each(|p| t.tie(&slide, &node(p)));
            if to.starts_with('J') {
                t.tie(&slide, to);
            }
        }
        for s in array(&e["sliders"]) {
            let group = text(&s["group"]);
            let slider = format!("{slide} {group}");
            anchor.insert(slider.clone());
            for x in array(&s["screws"]) {
                parts(text(&x["to"])).iter().for_each(|p| t.tie(&slider, &node(p)));
            }
            if array(&s["screws"]).is_empty() && s["kind"] == "direct" {
                let moved = m.parts.iter().filter(|p| p.group == group && !gone.contains(&p.id));
                moved.for_each(|p| t.tie(&slider, &node(p)));
            }
        }
    }
    let own_holes = d.rows("Slides/own_holes.csv");
    for h in own_holes.iter().filter(mine) {
        for p in parts(&h["part"]) {
            let k = format!("O {} {}", m.name, p.group);
            t.tie(&k, &node(p));
            anchor.insert(k);
        }
    }
    for h in l.unit_holes.iter().filter(mine) {
        for p in parts(&h["part"]) {
            anchor.insert(format!("H {} {}", m.name, p.group));
            if let Some(unit) = nearest(h, &units, &p.group) {
                t.tie(&node(p), &unit);
            }
        }
    }
    for e in &units {
        anchor.extend(array(&e["boxes"]).iter().map(|b| format!("U {} {}", text(&e["name"]), text(&b["group"]))));
    }
    // bought guides, cups and gears on the hole pattern of their maker
    for r in l.bolted.iter().filter(mine) {
        let (bought, made) = (re(&format!("^(?:{})", &r["bought_part"])), re(&format!("^(?:{})", &r["made_part"])));
        let word = &r["holes"];
        let drilled = |o: &Part| {
            word.is_empty()
                || l.unit_holes.iter().filter(mine).any(|h| h["part"] == *o.name && h["what"].contains(word))
        };
        for p in m.parts.iter().filter(|p| bought.is_match(&p.name) && !gone.contains(&p.id)) {
            for o in m.parts.iter().filter(|o| made.is_match(&o.name) && !gone.contains(&o.id) && !std::ptr::eq(*o, p))
            {
                if gap(p, o) < 0.6 && drilled(o) {
                    t.tie(&node(p), &node(o));
                }
            }
            if re("(?i)rail|carriage|shoe").is_match(&p.name) {
                anchor.insert(node(p));
            }
        }
    }
    // a sensor in a holder that is glued to its host: the host is the part of the same group that it touches
    for r in l.holders.iter().filter(mine).filter(|r| &r["holder"] == "in" && ["", "0"].contains(&&r["screws"])) {
        for p in parts(&r["item"]) {
            let host =
                |o: &&Part| o.group == p.group && o.id != p.id && !gone.contains(&o.id) && o.material != "bought";
            m.parts.iter().filter(host).filter(|o| gap(p, o) < 0.6).for_each(|o| t.tie(&node(p), &node(o)));
        }
    }

    let floor = re(r"^(Sole plate|Skid|Foot plate|rail shoe|Floor)");
    let mut base: HashSet<String> = parts("Sole plate").iter().map(|p| t.root(&node(p))).collect();
    base.extend(m.parts.iter().filter(|p| p.group == "fixed" && floor.is_match(&p.name)).map(|p| t.root(&node(p))));
    base.extend(held.iter().map(|h| t.root(h)));
    let good: HashSet<String> = anchor.iter().chain(&held).map(|a| t.root(a)).collect();
    let choice = d.rows("Parts/choice.csv");
    let far: HashSet<&str> = choice.iter().filter(mine).filter(|r| &r["how"] == "remote").map(|r| &r["item"]).collect();
    let (mut n, mut groups): (usize, Vec<(String, Vec<&Part>)>) = (0, vec![]);
    for p in
        m.parts.iter().filter(|p| !p.payload && !gone.contains(&p.id) && !away(p) && !far.contains(p.name.as_str()))
    {
        n += 1;
        let r = t.root(&node(p));
        let ok = if p.group == "fixed" { base.contains(&r) } else { good.contains(&r) };
        if !ok && !l.known.contains(&(m.name.clone(), p.name.clone())) {
            match groups.iter_mut().find(|g| g.0 == r) {
                Some(g) => g.1.push(p),
                None => groups.push((r, vec![p])),
            }
        }
    }
    let line = |(_, list): &(String, Vec<&Part>)| {
        let names: Vec<&str> = list.iter().map(|p| p.name.as_str()).collect();
        let near: BTreeSet<&String> = list.iter().filter_map(|p| touches.get(p.id.as_str())).flatten().collect();
        let near: Vec<&str> = near.iter().take(4).map(|s| s.as_str()).collect();
        format!("{} | {} | {} | touches {}", m.name, list[0].group, names.join(", "), near.join(", "))
    };
    (n, groups.iter().map(line).collect())
}

/// The unit whose body in the same group lies nearest to a hole.
fn nearest(h: &Row, units: &[&Value], group: &str) -> Option<String> {
    let k = crate::table::axis(&h["axis"]);
    let ends = [-1.0, 0.0, 1.0].map(|e| {
        let mut p = h.xyz();
        p[k] += e * h.f("depth");
        p
    });
    let mut best: Option<(f64, &str)> = None;
    for e in units {
        for b in array(&e["boxes"]).iter().filter(|b| text(&b["group"]) == group) {
            let (lo, hi) = (floats(&b["box"][0]), floats(&b["box"][1]));
            let far = |p: &P3| (0..3).map(|i| (lo[i] - p[i]).max(p[i] - hi[i]).max(0.0).powi(2)).sum::<f64>();
            let d = ends.iter().map(far).fold(f64::INFINITY, f64::min);
            let name = text(&e["name"]);
            if best.is_none_or(|(b, n)| d < b || (d == b && name < n)) {
                best = Some((d, name));
            }
        }
    }
    best.filter(|(d, _)| *d < 400.0).map(|(_, n)| format!("U {n} {group}"))
}

/// Every rail, unit, carriage and nut of a drive needs a joint of its own.
fn without_screws(d: &Design, l: &Lists) -> (usize, Vec<String>) {
    let mut have: HashMap<&str, HashSet<String>> = HashMap::new();
    for (t, names) in [(&l.fixings, ["clear_part", "thread_part"]), (&l.glued, ["part_a", "part_b"])] {
        for r in t.iter() {
            let list = have.entry(&r["machine"]).or_default();
            names.iter().for_each(|k| list.extend(r[k].split(" with ").next().unwrap().split('+').map(String::from)));
        }
    }
    for r in l.brackets.iter().filter(|r| &r["joint"] == "planned holes") {
        have.entry(&r["machine"]).or_default().insert(format!("{} of {}", &r["role"], &r["item"]));
    }
    let (mut n, mut bad) = (0, vec![]);
    for s in array(&d.json("data/stages.json")) {
        for b in array(&s["_solids"]) {
            let role = text(&b["role"]);
            if ["screw line", "cover", "belt loop", "pinion", "motor"].contains(&role) {
                continue;
            }
            n += 1;
            let (machine, name) = (text(&s["machine"]), format!("{role} of {}", text(&s["item"])));
            if !have.get(machine).is_some_and(|h| h.contains(&name)) {
                bad.push(format!("{machine} | {} | {name} | touches has no screws", text(&b["group"])));
            }
        }
    }
    (n, bad)
}

/// Holes of these are ours: the part sits in a holder, is made here or ordered to our drawing.
const OURS: [&str; 12] =
    ["in", "beside", "made", "none", "stage", "remote", "board", "custom", "test", "same", "make", "added"];
/// Looked at one by one: set screws in the hub of a pulley. The maker has the threads there.
const FINE: &str = r"^N01-LA(40-A41|52-A53)$";

/// Bought parts must be held as their maker says, and the holes for them must not meet other holes.
pub fn bolts(d: &Design) -> Answer {
    let machines = bodies::machines(d);
    let gone = bodies::replaced(d, &machines);
    let holders = d.rows("Holders/holders.csv");
    let choice = d.rows("Parts/choice.csv");
    let choice: HashMap<(&str, &str), &Row> = choice.iter().map(|r| ((&r["machine"], &r["item"]), r)).collect();
    let in_holder: HashSet<(&str, &str)> = holders.iter().map(|r| (&r["machine"], &r["item"])).collect();
    let mut bad = vec![];
    let guide = re(r"\b(MGN|HG[HRW]|VRU|SRFD|KK\d|SFU|SBR|LM\d)");
    for r in holders.iter().filter(|r| guide.is_match(&r["part_number"])) {
        let what = [&r["machine"], &r["item"], &r["part_number"], &r["holder"]].join(" | ");
        bad.push(format!("guide in a holder | {what} | "));
    }
    let slides = [d.json("Slides/plan.json"), d.json("Slides/own.json")];
    let (mut joints, mut pairs) = (0, 0);
    for m in &machines {
        let of_machine = |e: &&Value| text(&e["machine"]) == m.name;
        let mut away: HashSet<&str> = array(&slides[0]).iter().filter(of_machine).map(|e| text(&e["item"])).collect();
        away.extend(array(&slides[1]).iter().filter(of_machine).flat_map(|e| array(&e["replaces"])).map(text));
        let lost = |p: &Part| {
            gone.get(&m.name).is_some_and(|g| g.contains(&p.id))
                || away.contains(p.name.as_str())
                || away.contains(bare(&p.name).as_str())
        };
        let by_id: HashMap<&str, &Part> = m.parts.iter().map(|p| (p.id.as_str(), p)).collect();
        for j in d.rows(&format!("Machines/{}/joints.csv", m.name)).iter() {
            if !["screw", "threaded stud", "threaded body"].contains(&&j["type"]) || &j["n"] == "0" {
                continue;
            }
            for (a, b) in [("part_a", "part_b"), ("part_b", "part_a")] {
                let (Some(p), other) = (by_id.get(&j[a]), by_id.get(&j[b])) else { continue };
                if p.material != "bought"
                    || lost(p)
                    || other.is_some_and(|o| lost(o))
                    || in_holder.contains(&(&m.name, &p.name))
                {
                    continue;
                }
                joints += 1;
                let short = bare(&p.name);
                let c = choice.get(&(&m.name, &p.name)).or_else(|| choice.get(&(&m.name, &short)));
                let get = |k: &str| c.map_or("", |c| &c[k]);
                if !OURS.contains(&get("how")) && !re(FINE).is_match(&j["key"]) {
                    let to = other.map_or(&j[b], |o| o.name.as_str());
                    let what = format!("{} {} x {} to {to}", &j["key"], &j["screw"], &j["n"]);
                    let who = [&m.name, &p.name, get("part_number"), get("how")].join(" | ");
                    bad.push(format!("generic holes in a bought part | {who} | {what}"));
                }
            }
        }
        let holes = d.rows(&format!("Machines/{}/holes.csv", m.name));
        let mut by_part: BTreeMap<&str, Vec<&Row>> = BTreeMap::new();
        holes.iter().for_each(|h| by_part.entry(&h["part"]).or_default().push(h));
        for list in by_part.values() {
            for (i, a) in list.iter().enumerate() {
                for b in &list[i + 1..] {
                    if !a["joint"].contains("-SL") && !b["joint"].contains("-SL") {
                        continue;
                    }
                    pairs += 1;
                    let (k, pa, pb) = (crate::table::axis(&a["axis"]), a.xyz(), b.xyz());
                    let beside = (0..3).filter(|i| *i != k).map(|i| (pa[i] - pb[i]).powi(2)).sum::<f64>().sqrt();
                    if a["axis"] == b["axis"] && beside < 0.3 {
                        continue; // a recess round the same hole
                    }
                    if a["axis"] != b["axis"] && a["style"].starts_with('G') && b["style"].starts_with('G') {
                        continue; // two pipe threads that lead the same air: one is drilled on into the other
                    }
                    let wall = bores(a)
                        .iter()
                        .flat_map(|x| bores(b).into_iter().map(|y| near(x, &y) - x.2 - y.2))
                        .fold(f64::INFINITY, f64::min);
                    let head = a["style"].contains("counter") || b["style"].contains("counter");
                    if wall < if head { 0.1 } else { 0.4 } {
                        let hole = |h: &Row, p: P3| format!("{} {} {p:?}", &h["joint"], &h["axis"]);
                        let two = [hole(a, pa), hole(b, pb)].join(" | ");
                        bad.push(format!("two holes meet | {} | {} | {wall:.2} mm | {two}", m.name, &a["name"]));
                    }
                }
            }
        }
    }
    let seen = format!("{} holders, {joints} screw joints of bought parts and {pairs} pairs of holes", holders.len());
    Answer { bad, seen }
}

/// Axis and radius of a hole, and of the recess for its head.
fn bores(h: &Row) -> Vec<(P3, P3, f64)> {
    let k = crate::table::axis(&h["axis"]);
    let p = h.xyz();
    let end = |deep: f64| {
        let mut e = p;
        e[k] += h.f("into") * deep;
        e
    };
    let mut out = vec![(p, end(h.f("depth")), h.f("dia") / 2.0)];
    if h.f("cbore") > h.f("dia") {
        out.push((p, end(h.f("cbore_depth").max(0.1)), h.f("cbore") / 2.0));
    }
    out
}

/// Shortest distance between two lines along the axes of the machine.
fn near(a: &(P3, P3, f64), b: &(P3, P3, f64)) -> f64 {
    let one = |i: usize| {
        let (l1, h1) = (a.0[i].min(a.1[i]), a.0[i].max(a.1[i]));
        let (l2, h2) = (b.0[i].min(b.1[i]), b.0[i].max(b.1[i]));
        (l1 - h2).max(l2 - h1).max(0.0).powi(2)
    };
    (0..3).map(one).sum::<f64>().sqrt()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_chain_of_joints_holds() {
        let mut t = Ties::default();
        t.tie("a", "b");
        t.tie("b", "c");
        t.tie("d", "e");
        assert_eq!(t.root("a"), t.root("c"));
        assert_ne!(t.root("a"), t.root("e"));
    }

    #[test]
    fn crossing_holes_are_close() {
        let a = ([0.0, 0.0, 0.0], [10.0, 0.0, 0.0], 2.0);
        let b = ([5.0, 3.0, -5.0], [5.0, 3.0, 5.0], 2.0);
        assert_eq!(near(&a, &b), 3.0);
    }
}
