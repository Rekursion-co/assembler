# Use, build or contribute at your own risk

**Everything in this repository is an experiment on paper.** Nobody has built it, nobody has tested it, and no engineer, electrician or safety professional has approved it. It can be wrong in ways that hurt people, start a fire or destroy property. If you use it, build from it or work on it, you do that at your own risk.

This page counts for the drawings, models, programs, tables, prices, instructions, trials, issues, answers and everything else that we or other contributors share here.

## What can go wrong

The line has motors that start without warning, blades, presses, lifted loads, strong magnets, a laser, 48 V supplies with high current, mains voltage, heaters above 250 °C, solder and glue fumes, and lithium cells in its products. We looked for the dangers and wrote them into the [hazard list](design/Papers/Hazards_to_sign.md). The list is not complete, and nobody has signed it. The dangers we know and have not solved are in [SECURITY.md](SECURITY.md).

## If you use or build something

You decide, and you are responsible for the result. Before you make, wire, switch on, sell or lend anything:

1. **Check it yourself**, or ask somebody who can. A green check mark here only says that the files agree with each other.
2. **Follow the law where you live.** It may ask for licences, a risk assessment, inspections, a declaration of conformity or insurance.
3. **Leave special work to people who are allowed to do it.**

   | Work | Who |
   |---|---|
   | Mains voltage, cabinets, earth | A licensed electrician |
   | Safety circuit, guards, the hazard list | A competent person for machine safety |
   | Milling programs | A machinist, on their own machine |
   | Lifting, anchors in the floor | Somebody trained for it, with tested gear |
   | Welding | A welder with protection and fresh air |

4. **Never test alone.** Use a guard, a stop button and the right protection.
5. **Do not go around a lock.** The control program refuses to start real machines until the signatures in `design/Control/release.py` are there. The program is not a safety device, with or without them.

## If you contribute

- You take part as a volunteer. Nobody employs you, gives you orders or insures you.
- You choose what you do, with your own tools, in your own place. If a step looks unsafe, do not do it. Tell us with the form *Report a danger*. That is a contribution too.
- Work with tools is for adults. If you are under 18, stay with reading, drawing and programming, unless an adult who is responsible for you agrees and stands beside you.
- Each [trial](planning/README.md#trials) begins with *Before you start*. Read it, then think about what it forgot.
- Your own work comes without a promise too. You do not have to answer for what others build from it, as far as the law allows that.

## No warranty, no liability

As far as the law allows, rekursion and all contributors give no warranty of any kind, and are not liable for injury, damage, loss or cost that comes from this repository or from taking part in it. The files are shared as they are. The licences say the same in their own words: CERN-OHL-S-2.0 section 6, Apache-2.0 sections 7 and 8, and CC BY 4.0 section 5. If this page and a [licence](LICENSING.md) differ, the licence counts for the files under it.

**What this page does not do.** It takes away no right that the law gives you and that nobody can give up, for example under consumer law. It frees nobody from duties that the law gives them, for example an employer from the rules for safety at work. It is not legal advice.

If you do not agree with this, do not use the files and do not take part.
