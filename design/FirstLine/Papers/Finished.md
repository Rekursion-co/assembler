# When is the first line finished?

Made by `python design/src/first_papers.py`. Do not edit. **This is a proposal. Owner and partner agree on it, or on something else, before the first order.** Nobody has agreed to it yet.

| No | Condition | Limit | Where it comes from |
|---|---|---|---|
| A1 | Safety is signed | Every line of hazards.csv, validation.csv, validation_cells.csv and Electrician/tests.csv has a name and a date, and no finding of severity danger is open without a signature | FirstLine/README.md, step 13 |
| A2 | Each machine and each cell has passed its own sheet | Every line of Tests/tests.csv says passed | planning/machines.csv, column first_proof |
| A3 | The product is right | Ten boards SB8 one after the other. Each passes the electrical test at C-Passive-scanner and the camera check of Control/teach.py. At least nine of ten without repair by hand | The first fill holds the parts of ten boards. Nine of ten is an assumption |
| A4 | It runs without help | 48 hours in one piece without a safety stop. Stops that ask for material are counted and do not end the run | ROADMAP.md, stage 4 |
| A5 | The cells make what the line needs | One motor, one linear unit, one pallet of plates and one tray from the cells pass the tests P15, P21, P17 and P24 | planning/trials.csv |
| A6 | It can be kept alive | Spares.csv is on the shelf, settings are copied, the copy was put back once | assumption |
| A7 | People can run it | Two people have signed every line of training.csv that concerns them, and ran the line for one day without the builder | assumption |
| A8 | Papers are handed over | Every line of documents.csv is there or crossed out by the adviser | assumption |

- The 48 hours start again after a safety stop, a crash or a change of the program.
- A safety stop that a person makes to try it out does not count.
- What a missing condition means for money and time belongs into the contract and not here.

Signed for the owner: ____________________ Date: __________

Signed for the partner: ____________________ Date: __________
