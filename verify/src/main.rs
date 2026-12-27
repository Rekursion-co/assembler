//! The command line. See verify/README.md

use std::process::ExitCode;

use factory::judge::{Finding, Status, g};
use factory::physics::{recipe, values::Values};
use factory::table::Design;
use factory::{faults, geometry, models, picture, runner, scenes};

const HELP: &str = "\
cargo run --release -- COMMAND

run                     quick checks and all models, about a minute
run --tier standard     adds whole runs of the simulated factory, about five minutes
run --tier full         adds the checks that need FreeCAD or real time, about a quarter of an hour
run --only sweep N ...  some checks of evals/registry.csv
run --skip faults ...   all but these. GitHub runs them in a job of their own
run --accept            writes evals/baseline.csv. Explain every changed line in your pull request
run --accept-worse ID   accepts a result that got worse. Say in the pull request why

models [area ...]       the engineering models, one line for each result
shape [check ...]       collisions, screws and joints: sweep, stages, grip, jointmove, with every line they find
faults                  plants a fault for each model and shows who notices
scenes [name ...]       whole runs with the real control program: alone, together, oneproduct, made, madeproduct
broken                  breaks parts of the simulated factory and shows who notices
cell                    the motor cell of design/Motors with every fault on a line of its own
mill [stiff, proof]     the same for the mill cell of design/Mill. stiff writes its safe depths, proof plays its programs
linear                  the same for our own linear unit of design/Linear
lathe                   the same for the lathe cell of design/Lathe
gauge                   the same for the gauge cell of design/Gauge
axis                    the same for the axis cell of design/Axis
lift                    the same for the tray lift of design/Lift
price                   the price of a line step by step with cells and own boards, writes planning/price_plan.csv
motors                  the motors that the factory makes, writes design/Motors/data
oven [--search]         the solder recipe in the simulated oven. --search looks for a better one, --picture draws it";

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (what, rest) = args.split_first().map_or(("", &args[..]), |(a, b)| (a.as_str(), b));
    let d = Design::here();
    let good = match what {
        "run" => options(rest).is_some_and(|o| runner::run(&d, &o)),
        "models" => show(&d, "verify/results.csv", &models::run(&d, rest), rest.is_empty()),
        "shape" => {
            let list: Vec<_> =
                geometry::ALL.iter().filter(|c| rest.is_empty() || rest.iter().any(|r| r == c.id)).collect();
            let found = list.iter().map(|c| {
                let a = (c.run)(&d);
                a.bad.iter().for_each(|l| println!("  {l}"));
                println!("{}\n        {}", c.finding(&a).line(), a.seen);
                a.bad.is_empty()
            });
            found.filter(|good| !good).count() == 0 && !list.is_empty()
        }
        "scenes" => {
            let list: Vec<_> =
                scenes::ALL.iter().filter(|s| rest.is_empty() || rest.iter().any(|r| r == s.0)).collect();
            let found: Vec<Finding> = scenes::side_by_side(&list, 3, |s| (s.1)(&d)).into_iter().flatten().collect();
            show(&d, "physics/results.csv", &found, rest.is_empty())
        }
        "faults" => {
            let all = faults::run_some(&d, rest);
            all.iter().for_each(|c| println!("{}", c.line()));
            count(all.iter().filter(|c| c.yes()).count(), all.len(), "planted faults caught")
        }
        "broken" => {
            let all = scenes::spoil(&d);
            all.iter().for_each(|n| println!("{:8}{:52}{}", if n.yes { "noticed" } else { "MISSED" }, n.what, n.says));
            count(all.iter().filter(|n| n.yes).count(), all.len(), "broken parts noticed")
        }
        "cell" => {
            models::motormaking::show(&d);
            models::motorcell::every(&d)
        }
        "mill" if rest.iter().any(|r| r == "stiff") => {
            let long = rest.iter().any(|r| r == "long");
            models::millcell::stiff(&d, if long { &models::longmill::LONG } else { &models::chatter::SMALL });
            true
        }
        "mill" if rest.iter().any(|r| r == "proof") => {
            models::milling::prove(&d, if rest.iter().any(|r| r == "long") { "LongMill" } else { "Mill" });
            true
        }
        "mill" if rest.iter().any(|r| r == "long") => models::longmill::every(&d),
        "mill" => models::millcell::every(&d),
        "linear" => models::linear::every(&d),
        "lathe" => models::turning::every(&d),
        "gauge" if rest.iter().any(|r| r == "stiff") => {
            models::gauging::stiff(&d);
            true
        }
        "gauge" => models::gauging::every(&d),
        "lift" => models::lifting::every(&d),
        "axis" if rest.iter().any(|r| r == "stiff") => {
            models::fitting::stiff(&d);
            true
        }
        "axis" => models::fitting::every(&d),
        "motors" => models::maker::write(&d),
        "price" if rest.iter().any(|r| r == "places") => {
            models::first_line::show(&d);
            true
        }
        "price" => models::cost::write(&d),
        "oven" => oven(&d, rest),
        _ => {
            eprintln!("{HELP}");
            false
        }
    };
    if good { ExitCode::SUCCESS } else { ExitCode::FAILURE }
}

fn options(args: &[String]) -> Option<runner::Options> {
    let mut o = runner::Options { tier: "quick".into(), ..Default::default() };
    let mut last = "";
    for a in args {
        match a.as_str() {
            "--accept" => o.accept = true,
            "--tier" | "--only" | "--skip" | "--accept-worse" => last = a,
            _ if last == "--tier" && ["quick", "standard", "full"].contains(&a.as_str()) => o.tier = a.clone(),
            _ if last == "--only" => o.only.push(a.clone()),
            _ if last == "--skip" => o.skip.push(a.clone()),
            _ if last == "--accept-worse" => o.accept_worse.push(a.clone()),
            _ => {
                eprintln!("{a}?\n\n{HELP}");
                return None;
            }
        }
    }
    Some(o)
}

fn count(good: usize, all: usize, what: &str) -> bool {
    println!("\n{good} of {all} {what}");
    good == all
}

/// Prints results. Whether they are good enough is decided by `run`, which knows the accepted state.
fn show(d: &Design, file: &str, found: &[Finding], all: bool) -> bool {
    found.iter().for_each(|f| println!("{}", f.line()));
    let n = |s: Status| found.iter().filter(|f| f.status == s).count();
    println!("\n{} pass, {} fail, {} have no data yet", n(Status::Pass), n(Status::Fail), n(Status::NoData));
    if all {
        runner::save(&d.root.join(file), found);
    }
    !found.is_empty()
}

fn oven(d: &Design, args: &[String]) -> bool {
    let has = |word: &str| args.iter().any(|a| a == word);
    let (p, h, mut r) = (Values::new(d, "likely"), recipe::Heater::read(d), recipe::Recipe::read(d));
    if has("--search") {
        println!("looking for a recipe, about a minute");
        r = recipe::search(&p, h, &r, 3000).0;
    }
    r.0.iter().for_each(|x| println!("  {x:.2?}"));
    let run = recipe::play(&p, h, &r);
    println!(
        "{}\n{}",
        run.words(),
        if run.good() { "keeps to the data sheet of the paste".into() } else { run.faults().join(", ") }
    );
    if has("--picture") {
        let to = d.root.join("docs/media/solder-curve.svg");
        std::fs::write(&to, picture::solder_curve(&run)).expect("the picture can be written");
        println!("{}", to.display());
        return run.good();
    }
    let (share, why) = recipe::sure(&p, h, &r, 1000);
    println!(
        "As it is, it fits {} % of the ovens that are possible as long as nobody has measured one",
        g(100.0 * share)
    );
    why.iter().take(4).for_each(|(w, n)| println!("  {n:4} of 1000: {w}"));
    run.good()
}
