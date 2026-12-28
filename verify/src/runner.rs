//! Runs all checks and compares them with the last accepted state, evals/baseline.csv.
//!
//! The list of the checks is evals/registry.csv. Checks with `rust` in the column needs are part of this program. The others
//! are started as programs of their own: they test the Python program that will run the real machines, or they need FreeCAD.

use std::collections::{BTreeMap, HashMap, HashSet};
use std::process::Command;
use std::time::Instant;

use crate::judge::{Finding, Status, g};
use crate::scenes::{self, python, side_by_side};
use crate::table::{Design, Row, parse};
use crate::{faults, geometry, models};

const TIERS: [&str; 3] = ["quick", "standard", "full"];
const ALONE: [&str; 3] = ["realtime", "realpath", "cellstart"]; // must have the computer for themselves
const LONG: [&str; 12] = [
    "made",
    "madeproduct",
    "bench",
    "drivers",
    "vision",
    "feeds",
    "oneproduct",
    "together",
    "broken",
    "cellcontrol",
    "cellcontrol_long",
    "cellhardware",
]; // begin first

#[derive(Default)]
pub struct Options {
    pub tier: String,
    pub only: Vec<String>,
    pub skip: Vec<String>,
    pub accept: bool,
    pub accept_worse: Vec<String>,
}

#[derive(Clone)]
struct Done {
    id: String,
    status: Option<Status>, // none: skipped
    value: Option<f64>,
    better: String,
    seconds: u64,
    last: String,
}

impl Done {
    fn result(f: &Finding) -> Done {
        Done {
            id: f.id.clone(),
            status: Some(f.status),
            value: f.value,
            better: f.better().into(),
            seconds: 0,
            last: short(&f.worst),
        }
    }

    fn word(&self) -> String {
        self.status.map_or("SKIPPED".into(), |s| s.to_string())
    }
}

fn short(text: &str) -> String {
    text.chars().take(110).collect()
}

fn freecad() -> String {
    std::env::var("FREECAD_PYTHON").unwrap_or_else(|_| "C:/Program Files/FreeCAD 26.3/bin/python.exe".into())
}

/// Why a check cannot run on this computer.
fn missing(d: &Design, needs: &str) -> Option<&'static str> {
    if needs == "freecad" && !std::path::Path::new(&freecad()).exists() {
        return Some("FreeCAD not found, set FREECAD_PYTHON");
    }
    let pack = || crate::table::list(&d.path("Machines/N07")).iter().any(|f| f.ends_with(".step"));
    if ["freecad", "release"].contains(&needs) && !pack() {
        return Some("needs the release pack, see design/README.md");
    }
    None
}

/// A check that is a program of its own.
fn program(d: &Design, c: &Row) -> (Status, String) {
    let mut p = if &c["needs"] == "freecad" { Command::new(freecad()) } else { Command::new(python()) };
    if &c["needs"] == "freecad" {
        p.args(["-B", "-W", "ignore"]);
    } else {
        p.arg("-B");
    }
    p.args(c["command"].split_whitespace()).current_dir(d.path(""));
    p.env("OPENBLAS_NUM_THREADS", "1").env("PYTHONIOENCODING", "utf-8");
    // some of them let the simulated nest or factory run
    if let Some(l) = crate::scenes::built() {
        p.env("FACTORY_LIB", l);
    }
    let out = match p.output() {
        Ok(out) => out,
        Err(e) => return (Status::Fail, format!("does not start: {e}")),
    };
    let text = [out.stdout, out.stderr].map(|t| String::from_utf8_lossy(&t).into_owned()).concat();
    let lines: Vec<&str> = text.lines().filter(|l| !l.trim().is_empty()).collect();
    if !out.status.success() {
        let end = lines[lines.len().saturating_sub(25)..].join("\n");
        println!("\n--- {} failed\n{end}\n---", &c["id"]);
    }
    (if out.status.success() { Status::Pass } else { Status::Fail }, short(lines.last().unwrap_or(&"")))
}

/// A check that is part of this program. Gives its own state and the results that are compared one by one.
fn inside(d: &Design, command: &str) -> (Status, String, Vec<Finding>) {
    let state = |bad: usize, all: usize, what: &str| {
        (if bad == 0 { Status::Pass } else { Status::Fail }, format!("{} of {all} {what}", all - bad), vec![])
    };
    if let Some(c) = geometry::find(command) {
        let a = (c.run)(d);
        a.bad.iter().take(25).for_each(|l| println!("  {}: {l}", c.id));
        let status = if a.bad.is_empty() { Status::Pass } else { Status::Fail };
        return (status, format!("{}, {} {}", a.seen, a.bad.len(), c.what), vec![]);
    }
    match command {
        "models" => {
            let r = models::run(d, &[]);
            (Status::Pass, format!("{} results", r.len()), r)
        }
        "faults" => {
            let all = faults::run(d);
            all.iter().filter(|c| !c.yes()).for_each(|c| println!("  {}", c.line()));
            state(all.iter().filter(|c| !c.yes()).count(), all.len(), "planted faults caught")
        }
        "broken" => {
            let all = scenes::spoil(d);
            all.iter().filter(|n| !n.yes).for_each(|n| println!("  MISSED {}: {}", n.what, n.says));
            state(all.iter().filter(|n| !n.yes).count(), all.len(), "broken parts noticed")
        }
        scene => {
            let play = scenes::ALL.iter().find(|s| s.0 == scene).unwrap_or_else(|| panic!("no check {scene}")).1;
            let r = play(d);
            let worst = r.iter().filter(|f| f.status == Status::Fail).count();
            (Status::Pass, format!("{} results, {worst} fail", r.len()), r)
        }
    }
}

fn one(d: &Design, c: &Row) -> Vec<Done> {
    let mut mine =
        Done { id: c["id"].into(), status: None, value: None, better: String::new(), seconds: 0, last: String::new() };
    if let Some(why) = missing(d, &c["needs"]) {
        mine.last = why.into();
        return vec![mine];
    }
    let start = Instant::now();
    let mut more = vec![];
    let (status, last) = if &c["needs"] == "rust" {
        let (status, last, found) = inside(d, &c["command"]);
        more = found.iter().map(Done::result).collect();
        (status, last)
    } else {
        program(d, c)
    };
    (mine.status, mine.last, mine.seconds) = (Some(status), last, start.elapsed().as_secs());
    println!("  {:8}{:16}{:>4} s", mine.word(), mine.id, mine.seconds);
    more.insert(0, mine);
    more
}

/// Did it get worse than the accepted state?
fn worse(now: &Done, old: Option<&Row>) -> bool {
    let Some(status) = now.status else { return false };
    let Some(old) = old else { return status != Status::Pass };
    let was = Status::read(&old["status"]);
    if status != was {
        return status > was;
    }
    match (status, now.value) {
        (Status::Fail, Some(a)) if !old["value"].is_empty() => {
            crate::judge::slips(old.f("value"), a, now.better == "lower")
        }
        _ => false,
    }
}

pub fn run(d: &Design, o: &Options) -> bool {
    let start = Instant::now();
    let base = d.root.join("evals/baseline.csv");
    let table = d.rows("../evals/registry.csv");
    let unknown: Vec<_> =
        o.only.iter().chain(&o.skip).filter(|x| table.iter().all(|c| &c["id"] != x.as_str())).collect();
    if !unknown.is_empty() {
        println!("not in evals/registry.csv: {unknown:?}");
        return false;
    }
    let tier = TIERS.iter().position(|t| *t == o.tier).unwrap_or(0);
    let wanted = |c: &&Row| {
        !o.skip.iter().any(|x| *x == c["id"])
            && if o.only.is_empty() {
                TIERS[..=tier].contains(&&c["tier"])
            } else {
                o.only.iter().any(|x| *x == c["id"])
            }
    };
    let checks: Vec<&Row> = table.iter().filter(wanted).collect();
    let pick = |test: &dyn Fn(&Row) -> bool| {
        let mut l: Vec<&Row> = checks.iter().copied().filter(|c| test(c)).collect();
        l.sort_by_key(|c| !LONG.contains(&&c["id"]));
        l
    };
    let timed = |c: &Row| ALONE.contains(&&c["id"]);
    let rust = |c: &Row| &c["needs"] == "rust";
    // the first writes the control plan that the others read. The programs write tables that the models read
    let turns = [
        (1, pick(&|c| &c["id"] == "plant")),
        (scenes::workers().min(6), pick(&|c| &c["id"] != "plant" && !timed(c) && !rust(c))),
        (3, pick(&rust)),
        (1, pick(&timed)),
    ];
    if !o.skip.is_empty() {
        println!("left out on purpose, run them too: {}", o.skip.join(", "));
    }
    let mut done: Vec<Done> = vec![];
    for (workers, list) in &turns {
        let fresh = Design::new(&d.root); // tables may have been written again
        done.extend(side_by_side(list, *workers, |c| one(&fresh, c)).into_iter().flatten());
    }

    let old: Vec<Row> = std::fs::read_to_string(&base).map_or(vec![], |t| parse(&t));
    let old: BTreeMap<String, Row> = old.into_iter().map(|r| (r["id"].to_string(), r)).collect();
    let bad: HashSet<&str> = done.iter().filter(|x| worse(x, old.get(&x.id))).map(|x| x.id.as_str()).collect();
    let better = |x: &&Done| {
        x.status == Some(Status::Pass) && old.get(&x.id).is_some_and(|r| Status::read(&r["status"]) != Status::Pass)
    };
    let fixed: Vec<&str> = done.iter().filter(better).map(|x| x.id.as_str()).collect();
    println!();
    for x in &done {
        let id = x.id.as_str();
        let word = match () {
            _ if bad.contains(id) && !old.contains_key(id) => "NEW".into(),
            _ if bad.contains(id) => "WORSE".into(),
            _ if fixed.contains(&id) => "FIXED".into(),
            _ => x.word(),
        };
        if !id.contains('.') || ["NEW", "WORSE", "FIXED"].contains(&word.as_str()) {
            let value = x.value.map_or(String::new(), |v| format!("{}  ", g(v)));
            println!("{word:8}{id:32}{value}{}", x.last);
        }
    }
    let n = |s: Option<Status>| done.iter().filter(|x| x.status == s).count();
    let count = [Some(Status::Pass), Some(Status::Fail), Some(Status::NoData), None].map(n);
    println!(
        "\n{} pass, {} fail, {} without data, {} skipped. {} s",
        count[0],
        count[1],
        count[2],
        count[3],
        start.elapsed().as_secs()
    );
    if o.accept || !o.accept_worse.is_empty() {
        return accept(d, &done, &old, &bad, &o.accept_worse);
    }
    if !fixed.is_empty() {
        println!("Better than before: {}\nRun again with --accept so that it stays that way.", fixed.join(", "));
    }
    if !bad.is_empty() {
        let mut bad: Vec<_> = bad.into_iter().collect();
        bad.sort();
        println!("Worse than the accepted state: {}", bad.join(", "));
        return false;
    }
    true
}

/// Writes evals/baseline.csv. A result that got worse stays as it was, unless it is named.
fn accept(d: &Design, done: &[Done], old: &BTreeMap<String, Row>, bad: &HashSet<&str>, allowed: &[String]) -> bool {
    let mut no: Vec<&str> =
        bad.iter().copied().filter(|b| old.contains_key(*b) && !allowed.iter().any(|a| a == b)).collect();
    no.sort();
    let mut issue: HashMap<String, String> = HashMap::new();
    for f in d.rows("../planning/findings.csv").iter() {
        f["check"].split_whitespace().for_each(|c| drop(issue.insert(c.into(), f["id"].into())));
    }
    let line = |id: &str, status: &str, value: &str, better: &str| {
        let finding = if status == "PASS" { "" } else { issue.get(id).map_or("", |s| s) };
        [id, status, value, better, finding].map(String::from)
    };
    let mut lines: BTreeMap<String, [String; 5]> =
        old.iter().map(|(id, r)| (id.clone(), line(id, &r["status"], &r["value"], &r["better"]))).collect();
    for x in done.iter().filter(|x| x.status.is_some() && !no.contains(&x.id.as_str())) {
        let value = x.value.map_or(String::new(), |v| v.to_string());
        lines.insert(x.id.clone(), line(&x.id, &x.word(), &value, &x.better));
    }
    write(&d.root.join("evals/baseline.csv"), &["id", "status", "value", "better", "finding"], lines.values());
    println!("baseline written: {} lines", lines.len());
    if !no.is_empty() {
        println!("NOT accepted, because worse than before: {}", no.join(", "));
    }
    no.is_empty()
}

pub fn write<const N: usize>(
    path: &std::path::Path,
    head: &[&str; N],
    lines: impl Iterator<Item = impl AsRef<[String]>>,
) {
    let mut w = csv::Writer::from_path(path).unwrap_or_else(|e| panic!("{}: {e}", path.display()));
    w.write_record(head).unwrap();
    lines.for_each(|l| w.write_record(l.as_ref()).unwrap());
    w.flush().unwrap();
}

/// A table of results that people can read, one line for each.
pub fn save(path: &std::path::Path, found: &[Finding]) {
    let v = |v: Option<f64>| v.map_or(String::new(), |v| v.to_string());
    let one = |f: &Finding| {
        [
            f.id.clone(),
            f.question.clone(),
            v(f.value),
            f.unit.clone(),
            v(f.limit),
            f.better().into(),
            f.status.to_string(),
            f.worst.clone(),
            f.basis.clone(),
            f.note.clone(),
        ]
    };
    let head = ["id", "question", "value", "unit", "limit", "better", "status", "worst", "basis", "note"];
    write(path, &head, found.iter().map(one));
}

#[cfg(test)]
mod tests {
    use super::*;

    fn now(status: Status, value: f64) -> Done {
        let f = Finding { status, ..crate::judge::most("a.b", "", value, "", 1.0) };
        Done::result(&f)
    }

    fn was(status: &str, value: &str) -> Row {
        parse(&format!("id,status,value,better,finding\na.b,{status},{value},lower,\n")).remove(0)
    }

    #[test]
    fn worse_is_seen() {
        assert!(worse(&now(Status::Fail, 2.0), None));
        assert!(worse(&now(Status::Fail, 2.0), Some(&was("PASS", "1"))));
        assert!(worse(&now(Status::Fail, 2.0), Some(&was("FAIL", "1.9"))));
        assert!(worse(&now(Status::NoData, 2.0), Some(&was("PASS", "1"))));
        assert!(!worse(&now(Status::Fail, 2.0), Some(&was("FAIL", "2"))));
        assert!(!worse(&now(Status::Fail, 1.5), Some(&was("FAIL", "2"))));
        assert!(!worse(&now(Status::Pass, 0.5), None));
    }
}
