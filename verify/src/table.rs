//! Reads the tables of the design. For the tests of the checks, one table can be changed on its way in.

use std::collections::HashMap;
use std::ops::Index;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use regex::Regex;
use serde_json::Value;

/// One line of a table. `r["axis"]` is the text in the column axis.
#[derive(Clone, Debug)]
pub struct Row {
    names: Arc<Vec<String>>,
    cells: Vec<String>,
}

impl Row {
    fn at(&self, name: &str) -> Option<usize> {
        self.names.iter().position(|n| n == name)
    }

    pub fn has(&self, name: &str) -> bool {
        self.at(name).is_some()
    }

    /// The text in a column that not every table has.
    pub fn get(&self, name: &str) -> Option<&str> {
        self.at(name).map(|i| self.cells[i].as_str())
    }

    /// The number in a column, 0 if there is none.
    pub fn f(&self, name: &str) -> f64 {
        num(&self[name])
    }

    pub fn set(&mut self, name: &str, value: impl ToString) {
        let i = self.at(name).unwrap_or_else(|| panic!("no column {name}"));
        self.cells[i] = value.to_string();
    }

    pub fn cells(&self) -> &[String] {
        &self.cells
    }

    /// The numbers in the columns x, y and z.
    pub fn xyz(&self) -> [f64; 3] {
        [self.f("x"), self.f("y"), self.f("z")]
    }
}

impl Index<&str> for Row {
    type Output = str;
    fn index(&self, name: &str) -> &str {
        match self.at(name) {
            Some(i) => &self.cells[i],
            None => panic!("no column {name} in {:?}", self.names),
        }
    }
}

pub type Rows = Arc<Vec<Row>>;
pub type Change = Arc<dyn Fn(&mut Vec<Row>) + Send + Sync>;
pub type Bend = Arc<dyn Fn(&mut Value) + Send + Sync>;

/// A fault that is planted in one file of the design.
#[derive(Clone)]
pub enum Edit {
    Rows(Change),
    Json(Bend),
}

/// The number in a text, 0 if there is none.
pub fn num(text: &str) -> f64 {
    text.trim().parse().unwrap_or(0.0)
}

/// The numbers of a text like `1 2 3` or `40x20x5`.
pub fn numbers(text: &str, between: &[char]) -> Vec<f64> {
    text.split(between).filter(|v| !v.trim().is_empty()).map(num).collect()
}

/// x is 0, y is 1, z is 2.
pub fn axis(name: &str) -> usize {
    "xyz".find(name).unwrap_or_else(|| panic!("no axis {name}"))
}

/// Patterns are compiled once.
pub fn re(pattern: &str) -> Arc<Regex> {
    static KNOWN: Mutex<Option<HashMap<String, Arc<Regex>>>> = Mutex::new(None);
    let mut known = KNOWN.lock().unwrap();
    let known = known.get_or_insert_with(HashMap::new);
    if let Some(r) = known.get(pattern) {
        return r.clone();
    }
    let r = Arc::new(Regex::new(pattern).unwrap_or_else(|e| panic!("{e}")));
    known.insert(pattern.into(), r.clone());
    r
}

/// The first bracket of a pattern as text.
pub fn found(pattern: &str, text: &str) -> Option<String> {
    re(pattern).captures(text).map(|c| c.get(1).map_or("", |m| m.as_str()).to_string())
}

#[derive(Default)]
struct Read {
    rows: Mutex<HashMap<String, Rows>>,
    json: Mutex<HashMap<String, Arc<Value>>>,
}

/// The folder design/ with everything that was read from it.
#[derive(Clone)]
pub struct Design {
    pub root: PathBuf,
    read: Arc<Read>,
    planted: Vec<(String, Edit)>,
    changed: Arc<Read>,
    only: Option<String>,
}

impl Design {
    /// root: the folder of the repository.
    pub fn new(root: impl AsRef<Path>) -> Design {
        Design {
            root: root.as_ref().to_path_buf(),
            read: Arc::default(),
            planted: vec![],
            changed: Arc::default(),
            only: None,
        }
    }

    /// The repository that holds the folder this program was started in, or that it was built from.
    pub fn here() -> Design {
        let start = std::env::current_dir().unwrap_or_default();
        let up = start.ancestors().find(|p| p.join("design/data/axes.csv").exists());
        match up {
            Some(p) => Design::new(p),
            None => Design::new(Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap()),
        }
    }

    /// The same design with a fault in one file. Faults that were planted before stay.
    pub fn with(&self, table: &str, change: Edit) -> Design {
        let mut planted = self.planted.clone();
        planted.push((table.into(), change));
        Design { planted, changed: Arc::default(), root: self.root.clone(), read: self.read.clone(), only: None }
    }

    /// The same design for a reader who looks at one result only. A slow model may leave out the others.
    pub fn only(mut self, id: &str) -> Design {
        self.only = Some(id.into());
        self
    }

    /// Does anybody look at this result?
    pub fn wants(&self, id: &str) -> bool {
        self.only.as_deref().is_none_or(|o| o == id)
    }

    /// path: below design/.
    pub fn path(&self, path: &str) -> PathBuf {
        self.root.join("design").join(path)
    }

    pub fn exists(&self, path: &str) -> bool {
        self.path(path).exists()
    }

    pub fn text(&self, path: &str) -> String {
        let p = self.path(path);
        std::fs::read_to_string(&p).unwrap_or_else(|e| panic!("{}: {e}", p.display()))
    }

    /// A table below design/. A table that does not exist is an error, because a check without its data proves nothing.
    pub fn rows(&self, path: &str) -> Rows {
        let real = {
            let known = self.read.rows.lock().unwrap().get(path).cloned();
            known.unwrap_or_else(|| {
                let t = Arc::new(parse(&self.text(path)));
                self.read.rows.lock().unwrap().insert(path.into(), t.clone());
                t
            })
        };
        let changes: Vec<&Change> = (self.planted.iter())
            .filter_map(|(t, e)| if let Edit::Rows(c) = e { (t == path).then_some(c) } else { None })
            .collect();
        if changes.is_empty() {
            return real;
        }
        let mut kept = self.changed.rows.lock().unwrap();
        kept.entry(path.into())
            .or_insert_with(|| {
                let mut t = (*real).clone();
                changes.iter().for_each(|change| change(&mut t));
                Arc::new(t)
            })
            .clone()
    }

    /// A table, or nothing if it does not exist.
    pub fn rows_if(&self, path: &str) -> Option<Rows> {
        self.exists(path).then(|| self.rows(path))
    }

    pub fn json(&self, path: &str) -> Arc<Value> {
        let bends: Vec<&Bend> = (self.planted.iter())
            .filter_map(|(f, e)| if let Edit::Json(b) = e { (f == path).then_some(b) } else { None })
            .collect();
        let kept = if bends.is_empty() { &self.read.json } else { &self.changed.json };
        if let Some(v) = kept.lock().unwrap().get(path) {
            return v.clone();
        }
        let mut v = serde_json::from_str(&self.text(path)).unwrap_or_else(|e| panic!("{path}: {e}"));
        bends.iter().for_each(|bend| bend(&mut v));
        kept.lock().unwrap().insert(path.into(), Arc::new(v));
        self.json(path)
    }

    /// Files of all machines whose name fits a pattern, as (machine, path below design/), in order.
    pub fn of_machines(&self, name: &str) -> Vec<(String, String)> {
        let mut out = vec![];
        for d in list(&self.path("Machines")) {
            for f in list(&self.path(&format!("Machines/{d}"))) {
                if re(name).is_match(&f) {
                    out.push((d.clone(), format!("Machines/{d}/{f}")));
                }
            }
        }
        out
    }

    /// Everything that will be bought, one lower-case text per line.
    pub fn bill(&self) -> Vec<String> {
        let text = |r: &Row| format!("{} {} {}", &r["name"], &r["what"], &r["note"]).to_lowercase();
        self.rows("data/cost_lines.csv").iter().map(text).collect()
    }
}

/// Names in a folder, sorted.
pub fn list(folder: &Path) -> Vec<String> {
    let mut out: Vec<String> = std::fs::read_dir(folder)
        .map(|d| d.flatten().map(|e| e.file_name().to_string_lossy().into_owned()).collect())
        .unwrap_or_default();
    out.sort();
    out
}

pub fn parse(text: &str) -> Vec<Row> {
    let text = text.trim_start_matches('\u{feff}');
    let mut r = csv::ReaderBuilder::new().has_headers(false).flexible(true).from_reader(text.as_bytes());
    let mut lines = r.records().map(|l| l.expect("table"));
    let Some(head) = lines.next() else { return vec![] };
    let names: Arc<Vec<String>> = Arc::new(head.iter().map(String::from).collect());
    lines
        .map(|l| {
            let mut cells: Vec<String> = l.iter().map(String::from).collect();
            cells.resize(names.len().max(cells.len()), String::new());
            Row { names: names.clone(), cells }
        })
        .collect()
}

/// Numbers of a JSON list.
pub fn floats(v: &Value) -> Vec<f64> {
    v.as_array().map_or(vec![], |a| a.iter().map(|x| x.as_f64().unwrap_or(0.0)).collect())
}

/// Text of a JSON value, empty if it is none.
pub fn text(v: &Value) -> &str {
    v.as_str().unwrap_or("")
}

pub fn array(v: &Value) -> &[Value] {
    v.as_array().map_or(&[], |a| a.as_slice())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_quotes_and_marks() {
        let t = parse("\u{feff}a,b\r\n\"x, \"\"y\"\"\",2.5\r\n");
        assert_eq!(&t[0]["a"], "x, \"y\"");
        assert_eq!(t[0].f("b"), 2.5);
        assert_eq!(num("no number"), 0.0);
        assert_eq!(numbers("40x20x5", &['x']), [40.0, 20.0, 5.0]);
    }

    #[test]
    fn a_planted_fault_leaves_the_real_table_alone() {
        let d = Design::here();
        let bad = d.with("data/axes.csv", Edit::Rows(Arc::new(|t| t.clear())));
        assert!(bad.rows("data/axes.csv").is_empty());
        assert!(!d.rows("data/axes.csv").is_empty());
    }
}
