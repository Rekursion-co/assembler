//! What a check says: a value, its limit, and where it is worst. Unknown is NO DATA and never a pass.

use std::fmt;

#[derive(Clone, Copy, PartialEq, Eq, Debug, PartialOrd, Ord)]
pub enum Status {
    Pass,
    NoData,
    Fail,
}

impl fmt::Display for Status {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.pad(match self {
            Status::Pass => "PASS",
            Status::NoData => "NO DATA",
            Status::Fail => "FAIL",
        })
    }
}

impl Status {
    pub fn read(text: &str) -> Status {
        match text {
            "PASS" => Status::Pass,
            "NO DATA" => Status::NoData,
            _ => Status::Fail,
        }
    }
}

#[derive(Clone, Debug)]
pub struct Finding {
    pub id: String, // stable, used by evals/baseline.csv and by the issues. What stands before the point is its area
    pub question: String,
    pub value: Option<f64>,
    pub unit: String,
    pub limit: Option<f64>,
    pub lower: bool, // lower is better
    pub status: Status,
    pub worst: String,
    pub basis: String, // formula, standard or data sheet
    pub note: String,
}

/// Did a value that fails already get worse? Half a percent is not worth a word.
pub fn slips(before: f64, after: f64, lower: bool) -> bool {
    let slack = 0.005 * before.abs() + 1e-6;
    if lower { after > before + slack } else { after < before - slack }
}

/// At most this much.
pub fn most(id: &str, question: &str, value: impl Into<Option<f64>>, unit: &str, limit: f64) -> Finding {
    judge(id, question, value.into(), unit, limit, true)
}

/// At least this much.
pub fn least(id: &str, question: &str, value: impl Into<Option<f64>>, unit: &str, limit: f64) -> Finding {
    judge(id, question, value.into(), unit, limit, false)
}

/// None of these may exist. worst: the first few.
pub fn none(id: &str, question: &str, unit: &str, bad: &[String], show: usize) -> Finding {
    let shown = bad.iter().take(show).cloned().collect::<Vec<_>>().join(", ");
    most(id, question, bad.len() as f64, unit, 0.0).worst(shown)
}

/// Nobody can calculate this yet. It stays visible until somebody closes the gap.
pub fn missing(id: &str, question: &str, basis: &str, note: &str) -> Finding {
    let mut f = judge(id, question, None, "", 0.0, true);
    f.limit = None;
    f.basis(basis).note(note)
}

fn judge(id: &str, question: &str, value: Option<f64>, unit: &str, limit: f64, lower: bool) -> Finding {
    let status = match value {
        None => Status::NoData,
        Some(v) if v.is_nan() => Status::Fail,
        Some(v) if (lower && v <= limit) || (!lower && v >= limit) => Status::Pass,
        _ => Status::Fail,
    };
    Finding {
        id: id.into(),
        question: question.into(),
        value: value.map(|v| round(v, 4)),
        unit: unit.into(),
        limit: Some(limit),
        lower,
        status,
        worst: String::new(),
        basis: String::new(),
        note: String::new(),
    }
}

impl Finding {
    pub fn worst(mut self, text: impl Into<String>) -> Finding {
        self.worst = text.into();
        self
    }

    pub fn basis(mut self, text: impl Into<String>) -> Finding {
        self.basis = text.into();
        self
    }

    pub fn note(mut self, text: impl Into<String>) -> Finding {
        self.note = text.into();
        self
    }

    pub fn area(&self) -> &str {
        self.id.split('.').next().unwrap()
    }

    pub fn better(&self) -> &str {
        match (self.limit, self.lower) {
            (None, _) => "",
            (_, true) => "lower",
            _ => "higher",
        }
    }

    pub fn line(&self) -> String {
        let value = self.value.map_or("-".into(), |v| format!("{} {}", g(v), self.unit));
        let limit = self.limit.map_or(String::new(), |l| format!("{} {}", if self.lower { "≤" } else { "≥" }, g(l)));
        let worst: String = self.worst.chars().take(80).collect();
        format!("{:8}{:32}{value:>20}  {limit:10}{worst}", self.status, self.id)
    }
}

pub fn round(v: f64, places: usize) -> f64 {
    let r: f64 = format!("{v:.places$}").parse().unwrap_or(v);
    r + 0.0 // no minus zero
}

/// Six digits at most, without zeros at the end.
pub fn g(v: f64) -> String {
    if v == 0.0 || !v.is_finite() {
        return format!("{}", v + 0.0);
    }
    let e = v.abs().log10().floor() as i32;
    if !(-5..6).contains(&e) {
        return format!("{v:e}");
    }
    let s = format!("{v:.*}", (5 - e).max(0) as usize);
    if s.contains('.') { s.trim_end_matches('0').trim_end_matches('.').into() } else { s }
}

/// The largest value so far, and where. With equal values the later name in the alphabet stays, so that the order of the files does not matter.
#[derive(Clone, Debug)]
pub struct Worst {
    pub v: f64,
    pub at: String,
    sign: f64,
}

impl Worst {
    pub fn most() -> Worst {
        Worst { v: f64::NEG_INFINITY, at: String::new(), sign: 1.0 }
    }

    pub fn least() -> Worst {
        Worst { v: f64::INFINITY, at: String::new(), sign: -1.0 }
    }

    pub fn see(&mut self, v: f64, at: impl Into<String>) {
        let at = at.into();
        let (a, b) = (v * self.sign, self.v * self.sign);
        let name = if self.sign > 0.0 { at > self.at } else { at < self.at };
        if a > b || v.is_nan() || (a == b && name) {
            (self.v, self.at) = (v, at);
        }
    }

    /// Nothing seen is no value, and no value is NO DATA.
    pub fn value(&self) -> Option<f64> {
        (!self.v.is_infinite()).then_some(self.v)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unknown_is_never_a_pass() {
        assert_eq!(most("a.b", "", None, "", 1.0).status, Status::NoData);
        assert_eq!(most("a.b", "", f64::NAN, "", 1.0).status, Status::Fail);
        assert_eq!(most("a.b", "", Worst::most().value(), "", 1.0).status, Status::NoData);
        assert_eq!(most("a.b", "", 1.0, "", 1.0).status, Status::Pass);
        assert_eq!(least("a.b", "", 0.99, "", 1.0).status, Status::Fail);
    }

    #[test]
    fn numbers_look_as_people_write_them() {
        assert_eq!(g(0.0), "0");
        assert_eq!(g(162075.0), "162075");
        assert_eq!(g(0.8485), "0.8485");
        assert_eq!(g(24.079320113), "24.0793");
        assert_eq!(round(-0.00001, 4).to_string(), "0");
    }
}
