//! The C interface: Control/ of the design is a Python program, and it drives the simulated world through these calls.
//!
//! physics/bus.py is the other side. A world belongs to one thread. Every pointer that comes in was given out by
//! `world_new` and lives until `world_free`; texts end with a zero and are UTF-8.

use std::ffi::{CStr, CString, c_char};
use std::panic::{AssertUnwindSafe, catch_unwind};

use serde_json::{Value, json};

use super::world::World;
use super::{Case, nest};
use crate::table::{Design, array, text};

/// A world with its last answer, which stays valid until the next question.
pub struct Handle {
    world: World,
    answer: CString,
}

unsafe fn read<'a>(p: *const c_char) -> &'a str {
    unsafe { CStr::from_ptr(p) }.to_str().unwrap_or("")
}

fn build(root: &str, options: &str) -> World {
    let o: Value = serde_json::from_str(options).expect("options of a world");
    let mut d = Design::new(root);
    if let Some(build) = o["motors"].as_str() {
        d = crate::models::maker::with_table(&d, build);
    }
    let names: Vec<String> = array(&o["machines"]).iter().map(|m| text(m).to_string()).collect();
    let mut c = Case::new(&d, o["case"].as_str().unwrap_or("likely"), &names);
    for (k, v) in o["change"].as_object().into_iter().flatten() {
        c.p.set(k, v.as_f64().expect("a number"));
    }
    World::new(&c, o["joints"].as_str().unwrap_or("soft"))
}

/// options: {"machines": [], "case": "likely", "change": {"oven.film_W_m2K": 20}, "joints": "soft", "motors": "usual"}. Null if it fails.
///
/// # Safety
/// Both texts must end with a zero.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_new(root: *const c_char, options: *const c_char) -> *mut Handle {
    let (root, options) = unsafe { (read(root), read(options)) };
    match catch_unwind(|| build(root, options)) {
        Ok(world) => Box::into_raw(Box::new(Handle { world, answer: CString::default() })),
        Err(_) => std::ptr::null_mut(),
    }
}

/// # Safety
/// The world must not be used afterwards.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_free(h: *mut Handle) {
    drop(unsafe { Box::from_raw(h) });
}

/// what: names (drives, outputs, levels, machines) or report.
///
/// # Safety
/// The answer is valid until the next call of this function.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_ask(h: *mut Handle, what: *const c_char) -> *const c_char {
    let (h, what) = unsafe { (&mut *h, read(what)) };
    let w = &h.world;
    let a = match what {
        "names" => {
            let levels: Vec<_> = w.levels.iter().map(|l| json!([l.0, l.1, l.2])).collect();
            let outputs: Vec<_> = w.outputs.iter().map(|o| json!([o.0, o.1, o.2])).collect();
            json!({"drives": w.names, "outputs": outputs, "levels": levels, "machines": w.machines})
        }
        "report" => w.report(),
        _ => Value::Null,
    };
    h.answer = CString::new(a.to_string()).unwrap_or_default();
    h.answer.as_ptr()
}

/// The places (0) or the wanted places (1) of all drives, in counts. They stay at this address.
///
/// # Safety
/// Read only, until `world_free`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_places(h: *const Handle, wanted: i32) -> *const f64 {
    let s = unsafe { &(*h).world.seen };
    if wanted != 0 { s.demand.as_ptr() } else { s.at.as_ptr() }
}

/// For each drive: 1 has torque, 2 stands, 4 its brake is shut, 8 fault.
///
/// # Safety
/// Read only, until `world_free`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_flags(h: *const Handle) -> *const u8 {
    unsafe { (*h).world.seen.flags.as_ptr() }
}

/// Orders for one drive: 0 torque (a: on), 1 brake (a: open), 2 move (a: to, b: seconds), 3 halt, 4 clear the fault, 5 correct its place (a: by).
///
/// # Safety
/// k must be smaller than the number of drives.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_order(h: *mut Handle, k: usize, what: i32, a: f64, b: f64) {
    let w = unsafe { &mut (*h).world };
    match what {
        0 => w.torque(k, a != 0.0),
        1 => w.brake(k, a != 0.0),
        2 => w.go(k, a, b),
        3 => w.halt(k),
        4 => w.clear(k),
        _ => w.correct(k, a),
    }
}

/// The fault of a drive, or an empty text.
///
/// # Safety
/// As `world_ask`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_fault(h: *mut Handle, k: usize) -> *const c_char {
    let h = unsafe { &mut *h };
    h.answer = CString::new(h.world.fault(k)).unwrap_or_default();
    h.answer.as_ptr()
}

/// # Safety
/// k must be smaller than the number of outputs.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_out(h: *mut Handle, k: usize, on: i32) {
    unsafe { (*h).world.set(k, on != 0) }
}

/// Millivolts of a vacuum sensor.
///
/// # Safety
/// k must be smaller than the number of levels.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_level(h: *const Handle, k: usize) -> f64 {
    unsafe { (*h).world.level(k) }
}

/// °C of a thermocouple.
///
/// # Safety
/// The texts must end with a zero.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_temp(
    h: *const Handle,
    machine: *const c_char,
    slot: *const c_char,
    channel: u32,
) -> f64 {
    unsafe { (*h).world.temp(read(machine), read(slot), channel) }
}

/// Which machine has a job. Only then its shaking counts.
///
/// # Safety
/// m must be smaller than the number of machines.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_work(h: *mut Handle, m: usize, on: i32) {
    unsafe { (*h).world.work(m, on != 0) }
}

/// # Safety
/// The world must come from `world_new`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_mains(h: *mut Handle, on: i32) {
    unsafe { (*h).world.set_mains(on != 0) }
}

/// Plants a fault, for example "jam N08/X1". 0: it does not know that.
///
/// # Safety
/// The text must end with a zero.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_spoil(h: *mut Handle, what: *const c_char) -> i32 {
    unsafe { (*h).world.spoil(read(what)) as i32 }
}

/// Lets dt seconds pass. safe: the safety controller keeps the main contactors closed. Returns 0 if the simulation broke.
///
/// # Safety
/// The world must come from `world_new`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn world_step(h: *mut Handle, dt: f64, safe: i32) -> i32 {
    let w = unsafe { &mut (*h).world };
    catch_unwind(AssertUnwindSafe(|| w.step(dt, safe != 0))).is_ok() as i32
}

/// The nest of N22 with one sensor. options: {"sensor": "T1 30", "seed": 1, "fault": ""}. Null if there is no such sensor.
///
/// # Safety
/// Both texts must end with a zero.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nest_new(root: *const c_char, options: *const c_char) -> *mut nest::Nest {
    let (root, options) = unsafe { (read(root), read(options)) };
    let made = catch_unwind(|| {
        let o: Value = serde_json::from_str(options).expect("options of a nest");
        nest::new(&Design::new(root), text(&o["sensor"]), o["seed"].as_u64().unwrap_or(1), text(&o["fault"]))
    });
    made.ok().flatten().map_or(std::ptr::null_mut(), |n| Box::into_raw(Box::new(n)))
}

/// # Safety
/// The nest must not be used afterwards.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nest_free(h: *mut nest::Nest) {
    drop(unsafe { Box::from_raw(h) });
}

/// Lets so many milliseconds pass, while sled and press go to these places in mm. Returns 0 if the simulation broke.
///
/// # Safety
/// The nest must come from `nest_new`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nest_step(h: *mut nest::Nest, ms: u32, sled: f64, press: f64) -> i32 {
    let n = unsafe { &mut *h };
    catch_unwind(AssertUnwindSafe(|| n.step(ms, sled, press))).is_ok() as i32
}

/// Changes over the relays of the lid: 1 closed, 0 open.
///
/// # Safety
/// The nest must come from `nest_new`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nest_lid(h: *mut nest::Nest, first: i32, second: i32) {
    unsafe { (*h).lid([first != 0, second != 0]) }
}

/// One Modbus frame for the card C1. The answer goes into `out`, which has to hold 256 bytes. Returns its length, 0 for none.
///
/// # Safety
/// `q` must point to `n` bytes and `out` to 256.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nest_frame(h: *mut nest::Nest, q: *const u8, n: usize, out: *mut u8) -> usize {
    let (nest, q, out) =
        unsafe { (&mut *h, std::slice::from_raw_parts(q, n), std::slice::from_raw_parts_mut(out, 256)) };
    let a = catch_unwind(AssertUnwindSafe(|| nest.frame(q))).unwrap_or_default();
    out[..a.len()].copy_from_slice(&a);
    a.len()
}

/// What the sensor shows for known things after its calibration, as JSON. Returns the length, at most `room`.
///
/// # Safety
/// `out` must hold `room` bytes.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nest_report(h: *mut nest::Nest, out: *mut u8, room: usize) -> usize {
    let (nest, out) = unsafe { (&mut *h, std::slice::from_raw_parts_mut(out, room)) };
    let a = catch_unwind(AssertUnwindSafe(|| nest.report().to_string())).unwrap_or_default();
    let n = a.len().min(room);
    out[..n].copy_from_slice(&a.as_bytes()[..n]);
    n
}
