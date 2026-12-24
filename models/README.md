# Engineering models

Short calculations that ask what a builder would ask. They read the design tables, use a published formula and compare the answer with a limit.

```sh
python models/run.py              # all, writes results.csv
python models/run.py heat safety  # some areas
```

| File | Area | Examples |
|---|---|---|
| [motion.py](motion.py) | Motors, screws, brakes | Torque margin, whip of long screws, brakes on vertical axes |
| [structure.py](structure.py) | Strength and stiffness | Slip of screwed joints, bending of brackets and shelves, sway of the frame |
| [heat.py](heat.py) | Heat | Energy for soldering, cut-out rating, cabinet temperature, growth on a warm day |
| [electrical.py](electrical.py) | Power and signals | Wire load, voltage drop, protection at the source, bus time |
| [safety.py](safety.py) | People | Hazards without measures, failure rate, door lock time, safety parts not bought |
| [guides.py](guides.py) | Guides and fits | Slides that leave their guide, slides that stick, steps and shims for rail pairs |
| [making.py](making.py) | Workshop | Grip in the vice, thread drills, parts without drawing, travel of the mill, screws through two threads, frame lists |
| [process.py](process.py) | The work itself | Axes nobody moves, saw feed, vacuum, consumables |
| [vision.py](vision.py) | Cameras | Width of the picture, sharpness and fineness from the lens equation, targets, lenses on the buying list |
| [cost.py](cost.py) | Money | Price against the limit of US$162,075, cables nobody counted, lines without a price |

## Rules

1. **No import from `design/`.** A model that shares code with the design repeats its mistakes.
2. **Every result names its formula, standard or data sheet** in `basis`.
3. **Unknown is `NO DATA`** and never a pass. Write what is needed to close the gap.
4. **Say what is assumed.** Put assumed numbers at the top of the file with a comment.
5. **Plant a fault** in [evals/faults.py](../evals/faults.py) for every new model.
6. **A pass is not a proof.** These are first-order calculations. They find gross faults early and replace neither a specialist nor a test.

## Most wanted

These answer `NO DATA` today and would teach us most:

- `structure.frame_modes` has a beam model now. A bump test on the real frame would replace its assumed joint stiffness
- `tolerance.stack`: sum of tolerances for N08, N16 and N07
- `safety.fumes`: air flow and exposure for soldering and printing
- `electrical.emc` and `heat.small_actuators`: one bench test each

[results.csv](results.csv) has the latest values.
