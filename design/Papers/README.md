# Papers

**For the whole line of 56 machines, the second line. The first line has its own papers in [FirstLine/Papers](../FirstLine/Papers/README.md): use those for the first build.** Floor plan, fumes, hand steps, insulation test, inspection plan, trials and the test of the step drive serve both.

Prepared for the people who must decide, sign, connect or measure. **Nothing here is signed, sent or measured yet.**

| For | File |
|---|---|
| Safety consultant | [Risk_assessment.md](Risk_assessment.md), [Hazards_to_sign.md](Hazards_to_sign.md), [hazards.csv](hazards.csv), [Validation_plan.md](Validation_plan.md), [safety circuit](../Electrical/Safety/settings.md), [Fumes.md](Fumes.md) |
| Licensed electrician | [Electrician](Electrician/README.md) |
| Machinist | [Inspection_plan.md](Inspection_plan.md), with [inspection.csv](../Parts/inspection.csv) and [gauges.csv](../Parts/gauges.csv) |
| Buying | [Quotes](Quotes/request.md), every line with its part number: [to_order.csv](../Parts/to_order.csv), dates: [order_dates.csv](../Parts/order_dates.csv), by supplier: [order_plan.csv](../Parts/order_plan.csv) |
| Trials before the big order | [trials.csv](trials.csv), [Step_drive.md](Step_drive.md) |
| Crimps and screws of the board SB8, steps and form | [Hand_steps_SB8.md](Hand_steps_SB8.md), [hand_steps_form.csv](hand_steps_form.csv) |
| Insulation test by hand, step and form | [Insulation_test.md](Insulation_test.md), [insulation_form.csv](insulation_form.csv) |
| Assembly | [heavy.csv](heavy.csv): parts to lift with a crane or two people |
| | [Machines](../Machines): each folder has brackets.csv, the order for all screws, glue joints and clamps, with length, torque and side for the key |

Most delivery times in order_plan.csv are assumed. Write the quoted ones into `inputs/suppliers.csv` and run `python -B src/buying.py`.
