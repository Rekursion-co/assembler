# Test sheet: Whole line

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Safety | V1 Emergency stop, see Validation_plan.md | signed | validation.csv |  |  |  |
| 2 | Safety | V2 Stopping way, see Validation_plan.md | signed | validation.csv |  |  |  |
| 3 | Safety | V3 Doors, see Validation_plan.md | signed | validation.csv |  |  |  |
| 4 | Safety | V4 Restart from outside, see Validation_plan.md | signed | validation.csv |  |  |  |
| 5 | Safety | V5 Brakes, see Validation_plan.md | signed | validation.csv |  |  |  |
| 6 | Safety | V6 Guard, see Validation_plan.md | signed | validation.csv |  |  |  |
| 7 | Safety | V7 Loss of power, see Validation_plan.md | signed | validation.csv |  |  |  |
| 8 | Safety | V8 Instruction, see Validation_plan.md | signed | validation.csv |  |  |  |
| 9 | Safety | V9 Heaters and fire, see Validation_plan.md | signed | validation.csv |  |  |  |
| 10 | Safety | V10 Noise, light, fumes, see Validation_plan.md | signed | validation.csv |  |  |  |
| 11 | Safety | V11 Cells and line together, see Validation_plan.md | signed | validation.csv |  |  |  |
| 12 | Finished | A1 Safety is signed | Every line of hazards.csv, validation.csv, validation_cells.csv and Electrician/tests.csv has a name and a date, and no finding of severity danger is open without a signature | see Finished.md |  |  |  |
| 13 | Finished | A2 Each machine and each cell has passed its own sheet | Every line of Tests/tests.csv says passed | see Finished.md |  |  |  |
| 14 | Finished | A3 The product is right | Ten boards SB8 one after the other. Each passes the electrical test at C-Passive-scanner and the camera check of Control/teach.py. At least nine of ten without repair by hand | see Finished.md |  |  |  |
| 15 | Finished | A4 It runs without help | 48 hours in one piece without a safety stop. Stops that ask for material are counted and do not end the run | see Finished.md |  |  |  |
| 16 | Finished | A5 The cells make what the line needs | One motor, one linear unit, one pallet of plates and one tray from the cells pass the tests P15, P21, P17 and P24 | see Finished.md |  |  |  |
| 17 | Finished | A6 It can be kept alive | Spares.csv is on the shelf, settings are copied, the copy was put back once | see Finished.md |  |  |  |
| 18 | Finished | A7 People can run it | Two people have signed every line of training.csv that concerns them, and ran the line for one day without the builder | see Finished.md |  |  |  |
| 19 | Finished | A8 Papers are handed over | Every line of documents.csv is there or crossed out by the adviser | see Finished.md |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
