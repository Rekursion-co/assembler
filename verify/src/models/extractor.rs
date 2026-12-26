//! The extractor of design/Extractor, built twice: is every part held, does every screw fit, does the wheel turn freely?

use super::motorcell::{Cell, shapes};
use crate::judge::Finding;
use crate::table::Design;

pub fn run(d: &Design) -> Vec<Finding> {
    shapes(&Cell::of(d, "Extractor"), d, "extractor", "extractor", false, 4).0
}
