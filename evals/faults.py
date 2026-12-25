"""Plants faults in the design data and proves that the models notice them. A check that never fails proves nothing.

python evals/faults.py
"""

import concurrent.futures
import functools
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.dont_write_bytecode = True
from models import cost, electrical, guides, heat, lib, making, motion, process, safety, structure  # noqa: E402

MODULES = [cost, electrical, guides, heat, making, motion, process, safety, structure]


def every(change):
    """Apply a change to every row."""

    def f(rows):
        for r in rows:
            change(r)
        return rows

    return f


def first(where, change):
    """Apply a change to the first row that fits."""

    def f(rows):
        change(next(r for r in rows if where(r)))
        return rows

    return f


def times(column, k):
    return lambda r: r.update({column: str(lib.num(r[column]) * k)})


# fault, table it is planted in, change, result that has to get worse
FAULTS = [
    ('all loads eight times heavier', 'data/axes.csv', every(times('moved_kg', 8)), 'motion.screw_torque'),
    ('screws turn four times faster', 'data/axes.csv', every(times('motor_rpm', 4)), 'motion.screw_dn'),
    (
        'brake left off one vertical axis',
        'data/axes.csv',
        first(
            lambda r: r['dir'] == 'z' and r['brake'] == 'brake' and lib.num(r['moved_kg']) > 2,
            lambda r: r.update(brake='none'),
        ),
        'motion.vertical_brake',
    ),
    ('weaker brakes', 'Electrical/stopping.csv', every(times('motor_brake_Nm', 0.5)), 'motion.brake_margin'),
    ('screws hand-tight only', 'Machines/N07/joints.csv', every(times('clamp_N', 0.01)), 'structure.joint_friction'),
    (
        'bracket bends',
        'Stages/adapters.csv',
        first(lambda r: True, lambda r: r.update(bend_mm='0.4')),
        'structure.bracket_bend',
    ),
    ('cabinet with five times the motors', 'Electrical/drives.csv', every(times('watts', 5)), 'heat.cabinet_rise'),
    (
        'bed twice as long',
        'Machines/N18/parts.csv',
        first(lambda r: r['name'] == 'Sole plate', lambda r: r.update(size='4300x200x12')),
        'heat.bed_growth',
    ),
    (
        'oven wire too thin',
        'Machines/N09/wires.csv',
        every(lambda r: r.update(area_mm2='0.25') if r['area_mm2'] else None),
        'electrical.wire_load',
    ),
    (
        'long thin supply wire',
        'Machines/N09/wires.csv',
        every(lambda r: r.update(drop_pct='7')),
        'electrical.voltage_drop',
    ),
    (
        'fuse too big for its cable',
        'Electrical/feeds.csv',
        first(lambda r: r['cable_mm2'] == '0.75', lambda r: r.update(protection_A='10')),
        'electrical.rail_fuses',
    ),
    (
        'supply without a breaker',
        'Electrical/circuits.csv',
        first(lambda r: True, lambda r: r.update(breaker='')),
        'electrical.supply_breakers',
    ),
    ('feed cables five times as long', 'Electrical/feeds.csv', every(times('length_m', 5)), 'electrical.total_drop'),
    (
        'all supplies on one phase',
        'Electrical/circuits.csv',
        every(lambda r: r.update(phase='L1')),
        'electrical.contactor_load',
    ),
    (
        'one residual current device for all',
        'Electrical/circuits.csv',
        every(lambda r: r.update(residual_device='R1')),
        'electrical.leakage_sum',
    ),
    (
        'both heat limits on one contactor',
        'Electrical/heaters.csv',
        every(lambda r: r.update(second_opens=r['first_opens'])),
        'heat.cutout_current',
    ),
    (
        'soldering at 270 °C',
        'inputs/recipes.csv',
        first(lambda r: r['machine'] == 'N09' and r['value'] == '240', lambda r: r.update(value='270')),
        'heat.solder_curve',
    ),
    (
        'saw blade turns half as fast',
        'Machines/H-Stock-saw/moves.csv',
        every(lambda r: r['axis'].endswith('/R6') and times('target', 0.5)(r)),
        'process.saw_feed',
    ),
    (
        'small motor without an order',
        'Control/actions.csv',
        every(lambda r: r['output'].startswith('N08/F6') and r.update(action='')),
        'process.axes_commanded',
    ),
    ('price goes up by a tenth', 'data/cost_parts_only.csv', every(times('mid_USD', 1.1)), 'cost.parts_total'),
    (
        'a kind of cable is forgotten',
        'Electrical/terminals_to_buy.csv',
        first(lambda r: r['item'].startswith('signal cable'), lambda r: r.update(item='')),
        'cost.cables_counted',
    ),
    (
        'part watched by a camera check that does not exist',
        'inputs/watches.csv',
        first(lambda r: r['machine'] == 'N07' and r['duty'] == 'capture', lambda r: r.update(signal='-1vision: grip')),
        'electrical.watches_placed',
    ),
    (
        'part sensor 30 mm beside its place',
        'inputs/watches.csv',
        first(lambda r: r['decision'] == 'on the machine', lambda r: r.update(y=str(lib.num(r['y']) + 30))),
        'electrical.watches_placed',
    ),
    ('all sensors on one line', 'Control/address.csv', every(lambda r: r.update(line='1')), 'electrical.bus_scan'),
    (
        'hazard without a measure',
        'Papers/hazards.csv',
        first(lambda r: True, lambda r: r.update(measure='')),
        'safety.hazard_measures',
    ),
    (
        'remaining risk of a hazard not filled in',
        'Papers/hazards.csv',
        first(lambda r: True, lambda r: r.update(risk_left='')),
        'safety.hazard_measures',
    ),
    (
        'evidence of a hazard does not exist',
        'Papers/hazards.csv',
        first(lambda r: True, lambda r: r.update(evidence='Papers/none.csv')),
        'safety.hazard_measures',
    ),
    (
        'wire of an emergency stop button missing',
        'Electrical/Safety/wiring.csv',
        first(
            lambda r: 'S4' in (r['from_device'], r['to_device']), lambda r: r.update(from_terminal='', to_terminal='')
        ),
        'safety.function_wiring',
    ),
    (
        'locks open after two seconds',
        'Electrical/Safety/logic.csv',
        first(lambda r: r['name'] == 'STILL', lambda r: r.update(value='2')),
        'safety.function_wiring',
    ),
    (
        'door lock without its constant supply',
        'Electrical/Safety/wiring.csv',
        lambda R: [r for r in R if (r['to_device'], r['to_terminal']) != ('B2', 'R+')],
        'safety.function_wiring',
    ),
    (
        'thin cable to a door lock, two cores short',
        'Electrical/Safety/cables.csv',
        first(lambda r: r['cable'] == 'WB2', lambda r: r.update(take='control cable 4 x 0.22 mm2')),
        'safety.function_wiring',
    ),
    (
        'door lock without an escape release',
        'Parts/to_order.csv',
        first(lambda r: 'guard lock' in r['item'], lambda r: r.update(item='Door switches with guard lock')),
        'safety.parts_bought',
    ),
    (
        'gloves for the blades not bought',
        'data/cost_lines.csv',
        lambda R: [r for r in R if 'Cut-resistant' not in ' '.join(str(v) for v in r.values())],
        'safety.parts_bought',
    ),
    (
        'bench trial without a safety text',
        'Papers/trials.csv',
        first(lambda r: True, lambda r: r.update(before_you_start='')),
        'safety.trials_safe',
    ),
    (
        'process trial that does not say who may do it',
        '../planning/trials.csv',
        first(lambda r: r['id'] == 'P04', lambda r: r.update(who='')),
        'safety.trials_safe',
    ),
    (
        'one fault of the safety circuit is dangerous',
        'Electrical/Safety/faults.csv',
        first(lambda r: True, lambda r: r.update(dangerous='1: power stays on')),
        'safety.function_wiring',
    ),
    (
        'two drives in one place',
        'Electrical/Cabinets/layout.csv',
        lambda R: [dict(r, x=R[1]['x'], y=R[1]['y']) if r is R[0] else r for r in R],
        'electrical.cabinet_layout',
    ),
    (
        'wire in the cabinet with an open end',
        'Electrical/Cabinets/connections.csv',
        first(lambda r: True, lambda r: r.update(to_device='')),
        'electrical.cabinet_layout',
    ),
    (
        'a machine without its earth wire',
        'Electrical/Cabinets/earth.csv',
        first(lambda r: r['part'] == 'machine N09', lambda r: r.update(part='')),
        'electrical.cabinet_layout',
    ),
    (
        'cabinet gets hot',
        'Electrical/Cabinets/heat.csv',
        every(times('inside_C_with_fans', 1.4)),
        'electrical.cabinet_layout',
    ),
    (
        'second brake of N01 on the feed that a stop leaves on',
        'Machines/N01/cores.csv',
        first(lambda r: r['device_terminal'] == '24S+', lambda r: r.update(device_terminal='24L+')),
        'electrical.stop_feed',
    ),
    (
        '1 A fuse for the 1.3 A of that brake',
        'Electrical/feeds.csv',
        first(lambda r: r['feed'] == 'N01 switched', lambda r: r.update(protection_A='1.0')),
        'electrical.stop_feed',
    ),
    (
        'lever switch on the winding arm',
        'Electrical/home_switches.csv',
        first(lambda r: r['axis'] == 'E-Winder/R7', lambda r: r.update(mount='micro switch SS-5GL')),
        'electrical.home_switch_speed',
    ),
    (
        'hood three times as far from the work',
        'inputs/fumes.csv',
        every(lambda r: r['distance_m'] and times('distance_m', 3)(r)),
        'safety.fume_air',
    ),
    ('hood catches only half', 'inputs/fumes.csv', every(times('caught', 0.5)), 'safety.fumes'),
    (
        'safety function fails more often',
        'Electrical/safety.csv',
        every(times('failures_per_hour', 20)),
        'safety.function_level',
    ),
    ('axis that stops slowly', 'Electrical/stopping.csv', every(times('stop_s', 40)), 'safety.door_lock_time'),
    (
        'drawing that does not agree',
        'data/drawcheck.csv',
        first(lambda r: True, lambda r: r.update(result='hole missing')),
        'making.drawings_agree',
    ),
    (
        'wrong tapping drill',
        'Frame/holes.csv',
        first(lambda r: r['kind'] == 'tapped', times('dia', 1.2)),
        'making.thread_drills',
    ),
    (
        'frame part that is not in the model',
        'Frame/parts.csv',
        first(lambda r: r['make'] == 'MAKE', lambda r: r.update(ids='9999')),
        'making.frame_lists',
    ),
    (
        'sill hole 7.5 mm beside its screw',
        'Frame/holes.csv',
        first(
            lambda r: r['name'] == 'Bed sill' and r['kind'] == 'rivet nut' and r['M'] == '5',
            lambda r: r.update(y=str(lib.num(r['y']) + 7.5)),
        ),
        'making.frame_lists',
    ),
    (
        'program for a frame part that was replaced',
        'Programs/index.csv',
        first(lambda r: r['machine'] == 'Frame', lambda r: r.update(part='095')),  # a shelf panel, ribbed sheet now
        'making.frame_lists',
    ),
    (
        'program that leaves the table',
        'Programs/index.csv',
        first(lambda r: r['program'], lambda r: r.update(travel_mm='1200x100')),
        'making.travel',
    ),
    (
        'bar that stands too high',
        'Programs/index.csv',
        first(lambda r: r['program'], lambda r: r.update(height_mm='2436')),
        'making.travel',
    ),
    (
        'thread cut through the spacer plate too',
        'Stages/fixings.csv',
        first(
            lambda r: ' with J' in r['thread_part'],
            lambda r: r.update({r['along']: str(lib.num(r[r['along']]) - 5 * lib.num(r['into']))}),
        ),
        'making.double_threads',
    ),
    (
        'head sunk into the spacer plate',
        'Stages/fixings.csv',
        first(lambda r: ' with J' in r['thread_part'], lambda r: r.update(clear_mm='5')),
        'making.held_parts',
    ),
    (
        'bracket screw beside the plate of a drive',
        'Stages/fixings.csv',
        first(
            lambda r: r['thread_part'].startswith('rail of ') and r['kind'] == 'new',
            lambda r: r.update({q: str(lib.num(r[q]) + 40) for q in 'xyz' if q != r['along']}),
        ),
        'making.plate_screws',
    ),
    (
        'screw through the idler of a belt loop',
        'Stages/fixings.csv',
        first(
            lambda r: r['axis'] == 'N03/Z2',
            lambda r: r.update(along='y', into='1', x='954.0', y='2057.0', z='862.25', thread_mm='8.0'),
        ),
        'making.idlers',
    ),
    (
        'bracket whose screws sit in one spot',
        'Stages/fixings.csv',
        every(
            lambda r: r.update(x='850.0', y='2430.0', z='470.0') if r['axis'] == 'N07/Z8' else None,
        ),
        'making.twist',
    ),
    (
        'head of a screw deep inside its bracket',
        'Stages/fixings.csv',
        first(
            lambda r: re.fullmatch(r'J\d+', r['clear_part']) and lib.num(r['sunk_mm']) > 10,
            lambda r: r.update(sunk_mm=str(lib.num(r['sunk_mm']) - 9)),
        ),
        'making.way_in',
    ),
    (
        'brackets of all machines in one place',
        'Stages/adapters.csv',
        every(lambda r: r.update(machine='N01')),
        'making.pieces_apart',
    ),
    (
        'motor on a flat cable',
        'data/cable_loops.csv',
        first(
            lambda r: r['what'].startswith('X linear motor motor'),
            lambda r: r.update(shape='U loop, flat cable'),
        ),
        'electrical.cable_room',
    ),
    ('frame that shakes ten times harder', 'data/frame_sway.csv', every(times('per_N', 10)), 'structure.frame_modes'),
    (
        'rail pair without its steps',
        'Machines/N16/brackets.csv',
        lambda rows: [r for r in rows if not (r['do'] == 'shim' and 'N16/X1' in r['note'])],
        'tolerance.rail_pairs',
    ),
    (
        'second rail tightened at once',
        'Machines/N08/brackets.csv',
        every(lambda r: r.update(note=r['note'].replace('finger tight only', 'tight'))),
        'tolerance.rail_pairs',
    ),
    (
        'no shim foil bought',
        'inputs/prices.csv',
        lambda rows: [r for r in rows if 'shimfoil' not in r['match'].lower().replace(' ', '')],
        'tolerance.rail_pairs',
    ),
    (
        'part without a finish',
        'Machines/N07/parts.csv',
        first(lambda r: r['make'] == 'MAKE', lambda r: r.update(finish='')),
        'making.finish_named',
    ),
]


@functools.lru_cache
def sound():
    """What each check says about the real design, and which models it belongs to."""
    return {r.id: (r, m) for m in MODULES for r in m.run()}


def plant(i):
    """Plant one fault and run the models that have to notice it."""
    name, path, change, id = FAULTS[i]
    before, owner = sound()[id]
    real = lib.rows
    planted = lambda p: change(real(p)) if str(p).replace('\\', '/').endswith(path) else real(p)
    users = [m for m in (lib, *MODULES) if hasattr(m, 'rows')]  # lib too: bill() reads there
    for m in users:
        m.rows = planted
    try:
        r = next(r for r in owner.run() if r.id == id)
    finally:
        for m in users:
            m.rows = real
    caught = r.status == 'FAIL' and before.status != 'FAIL'
    return caught, f"{'caught' if caught else 'MISSED':8}{name:42}{id:32}{before.value} -> {r.value}"


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    with concurrent.futures.ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        got = list(pool.map(plant, range(len(FAULTS))))
    for _, line in got:
        print(line)
    n = sum(c for c, _ in got)
    print(f'\n{n} of {len(FAULTS)} planted faults caught')
    return 0 if n == len(FAULTS) else 1


if __name__ == '__main__':
    sys.exit(main())
