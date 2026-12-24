# Trial bobbin | passive fit study

Drawn and checked on the computer only, nominal fit. No physical measurements, speed rating, insulation claim or load test. The manual trial is open. It is not a part of a working machine.

## First decision

Measure the smooth shaft at three positions and in two directions. Keep raw readings, uncertainty, calibration and the lot. Then check the bobbin bore and both washers. The proposed screening bands are 7.98 to 8.02 mm for the shaft and 8.40 to 8.60 mm for these bores. Hold if any uncertainty interval crosses a limit. These new screening limits are for this exercise only.

## Parts for a static stack

Obtain two identical stands, two end washers and one trial bobbin from the STEP drawings in this folder. Use stable, deburred polymer for a cold mock-up. Make or source a spare bobbin for an independent reset. Obtain one smooth straight 8 mm shaft at least 150 mm long, a flat base, four clamps, two flanged bushes and two collars. Confirm actual fit and separate retention before use. The digital model assumes 12 mm OD by 10 mm bodies with 8.10 mm bores, outward 16 by 2 mm flanges and 16 by 8 mm collars with 8 mm bores. These are proposed purchase envelopes. Verify the actual bush and collar drawings. No wire, drive, power or host is needed.

1. On a flat base locate both feet with X edges aligned and upright centres at Y = -40 and +40 mm. Clamp independently. Each 64 by 36 by 6 foot has four 5.5 mm through holes on 48 by 24 centres. The shoulder is 10 mm thick. Cross-bores are 12.2 mm on the Y axis at X = 32 and Z = 40 mm above the base.
2. Check the nominal 0.2 mm diametral housing clearance. Retain bushes separately, flanges out. Check alignment with the bare shaft. Stop at bind, movement or uncertain retention. Record bare shaft indicator range.
3. Centre a collar, washer, bobbin, washer and collar between the stands. The 70 mm opening leaves 28 mm after the 26 mm stack and two 8 mm collars. Allow for actual protrusions and restrain end travel. Align the lead holes. Check the shaft, hub contact and pinch points without force. Mark slip. Only after a local review, turn slowly by hand to check the flange with a stationary indicator. Never energise. Stop at rub, bow, slip or instability.
4. Remove and reset before repeating. Keep rejects. Replace a worn washer as a pair from the same matched revision, then repeat the original checks. Quarantine mixed revisions. Fit alone says nothing about winding duty.

## Geometry and edit

Read dimensions.json for washer OD in mm. Local bobbin and washer axis is +Z from the low face. Rotate -90 degrees about X onto +Y in the stand frame. The barrel is 20 mm OD by 16 mm, between two 32 by 2 mm flanges. Each flange has one aligned 2 mm hole on radius 12 along +X. Washer thickness is 3 mm. Bores are 8.5 mm. Do not scale from paper.

The parts come from our own winding bench. Use FreeCAD 26.3 bundled Python with Part, no add-ons. From a working copy run python model.py to check the three supplied STEP solids against the editable shapes and test all pairwise intersections with nominal bought envelopes. The volume threshold is 0.001 cubic millimetres. The test omits fasteners, clamps, bush retention, tolerances, stiffness and process variation. Edit dimensions.json or model.py together with drawings, then run python model.py --export to write rebuilt/ in the working directory. Review before replacing exports in a new revision. Rerun the check. STEP headers can vary.
