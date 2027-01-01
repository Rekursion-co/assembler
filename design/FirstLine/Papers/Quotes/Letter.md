# Letters for the quotes of the first line

Made by `python design/src/first_papers.py`. Do not edit. **Not sent to anybody.** Our own expected prices stand only in [overview.csv](overview.csv): do not pass that file on. What stands in angle brackets is filled in by the person who sends it.

| List | Lines | With a question of their own |
|---|---|---|
| Air_and_vacuum | 40 | 11 |
| Belts_bearings_guides | 281 | 5 |
| Cables_and_wiring | 272 | 17 |
| Contract_work | 21 | 9 |
| Control_and_power | 206 | 1 |
| Cutters_and_wheels | 40 | 34 |
| First_fill | 20 | 0 |
| Laser_and_optics | 4 | 2 |
| Lenses_cameras_sensors | 48 | 3 |
| Metal_and_stock | 35 | 0 |
| Motors_and_drives | 180 | 4 |
| Other_bought_parts | 485 | 34 |
| Own_boards | 15 | 0 |
| Screws_and_small_parts | 68 | 0 |
| Workshop_machines | 33 | 0 |
| Nothing_to_ask | 81 | 0 |

Every line of [order.csv](../../../FirstLine/order.csv) stands in exactly one of these lists. [Nothing_to_ask.csv](Nothing_to_ask.csv) holds what is made here or comes with another line: no letter. 120 lines have a question of their own in the column question, 10 more lines that said "ask" need none, see [questions.csv](questions.csv).

## Letter for bought parts

> Subject: request for a quote, list <name of the list>
>
> Hello,
>
> we are building one automatic assembly line in Australia. Please quote the attached list. For each line we need:
>
> 1. the exact part number and maker that you offer. An equal part of another maker is welcome if you name it and send its data sheet
> 2. the price for the quantity in the list and for one piece, with currency and tax
> 3. the days from order until it leaves your store, and your days of holiday in the next three months
> 4. the answer to the question, where the column question has one
>
> Please name freight to <town, postcode>, Australia, once by air and once by sea, duty unpaid, and the size and weight of the packing. For anything with a battery, a pressure tank, glue or paint please send the safety data sheet and say how it travels.
>
> We want one piece of each part first and the rest after a trial. How long is the price valid, and what does a second batch within six weeks cost?
>
> Please answer by <date>. <Name, company, telephone>

## Letter for work to our drawings

> Subject: request for a quote, parts to drawing
>
> Hello,
>
> please quote the parts of the attached list to the drawings that it names (file and page). All sizes are in mm. Sizes without a tolerance: ISO 2768-m. Edges broken 0.2 to 0.5 mm. Welds: ISO 5817 level C in steel, ISO 10042 level C in aluminium. The finish stands in the list for each part.
>
> Please send: price for one and for the quantity of the list, time, the certificate of the material (EN 10204, 2.2, and 3.1 for parts marked welded), a report with the sizes that have a tolerance, and each place where you would like to change the drawing to make it cheaper. Do not change anything without a written yes.
>
> The first piece of each part comes alone and is measured here. Please start with the rest after our yes.
>
> Please answer by <date>. <Name, company, telephone>

List for this letter: [drawn_parts.csv](drawn_parts.csv), 3373 rows. The plan makes these parts in the own workshop. The list is for a partner who wants to give some of them away.

**Milling programs are not part of any request (F04).** A shop that asks for them gets the drawings.

## Letter for the own boards

> Hello,
>
> please quote boards with parts and assembly: Gerber and drill files, parts list with your shop numbers, and the placement file are attached. Four layers or two as the files say. Please check the turn of each part on the first board against the drawing and send a photo before you make the rest. Price for five and for the quantity of the list, time, and what you need from us?

Files: folder [electronics/board_house](../../../../electronics/board_house), made by `python electronics/positions.py`.

## Who gets a letter

Ask three suppliers for the ten dearest lines of each list, one for the rest. The names of shops that we have seen stand in the column seen_at.
