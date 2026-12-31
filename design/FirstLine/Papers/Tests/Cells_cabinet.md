# Test sheet: Cells cabinet

Made by `python design/src/first_papers.py`. Do not edit. Limits come from the design data. Empty means: not tested. The same lines stand in [tests.csv](tests.csv).

| No | Group | What | Limit | Tool | Result | Name | Date |
|---|---|---|---|---|---|---|---|
| 1 | Safety | CC-1 The line stops the cells. Open a door of the line, press a stop button of the line, let the line run again | All four cells stop each time. They stay off until the line may run | stop watch, lamp |  |  |  |
| 2 | Safety | CC-2 A cell does not stop the line. Press the stop button of each cell while the line runs without parts. Read the plate at each button | All four cells stop, the line goes on. Every plate says so | none |  |  |  |
| 3 | Safety | CC-3 What stays live. Press the stop of the line and of the cells. Measure at the places with the label "live with the stop pressed" and at the feed of this cabinet | Every place that is still live has its label and a cover | voltmeter |  |  |  |
| 4 | Function | CC-4 Current at full load. Line and all four cells at work, laser onto its block, all heaters on. Measure the three phases for 15 minutes | No phase above the breaker of the building, limit in Electrician/mains.csv | three current clamps |  |  |  |
| 5 | Function | CC-5 Warmth inside. Doors shut, new mats, two hours at work. Then cover the grille of one fan with a card for an hour | At most 6.5 °C warmer than the hall, and the page of the gauge cell knows the same within 1.5 °C. With the card it warns within an hour | two thermometers |  |  |  |
| 6 | Safety | CC-6 The two contacts of the line do not agree. Take one of the two wires from the line off | The cells stop after 8 s at the latest and stay off until the supply was switched off and on | stop watch, lamp |  |  |  |

Serial number: __________ Passed: yes / no. Name, signature, date: ______________________________
