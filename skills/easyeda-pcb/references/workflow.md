# From idea to Gerber

`auto.py go` runs these stages and stops at every gate that is open; `scenarios.md` holds the other jobs (check, repair, change a part, release …). This page explains what a good result of each stage is.

Each stage has a gate. Do not start the next stage while the gate is open: a mistake found one stage later costs about ten times as much work.

## 0. Prepare
`doctor.py`, then an empty folder for the board. `epcb.py new NAME` creates the project and opens a visible window: the owner likes to watch. `git init` in the folder is worth it, routes and pages are plain text.

## 1. Understand the product
Write `spec.md` from the template. Settle these before anything else, because each one can overturn a finished layout:
- What it is, who holds it, how it is powered, the longest run time expected.
- Outside size, which side carries parts, what sits on or under the board, where cables leave and fold, where fingers and screws go. Ask for a sketch or a photo if it is unclear. If it mounts on something, get the STEP model (`mechanics.md`).
- Highest voltage and current of every rail, not the typical one.
- Budget: number of layers, board size under 100 × 100 mm, no options that cost extra.
- Look at two or three known products of the same kind and note what they do differently and why.

*Gate:* the owner has seen the spec, or told you to decide alone.

## 2. Parts
Choose with `parts.py stock`. Plenty of stock comes before a small price advantage. Read every datasheet as described in `datasheets.md` and write the facts that decide the design into the spec with page numbers.

*Gate:* every IC has a page of notes: pinout, limits, required external parts, layout advice, states at power-up.

## 3. Power budget
A table of rails with typical and maximum current, then `calc.py` for dividers, coils, regulators. Decide linear or switching from the heat, not from habit. Check every maximum rating against the highest voltage that can appear: charger maximum, hot-plug ringing, a regulator that fails high. Add a line for the worst heat in the closed case: loss of the charger and of every linear regulator while charging, with everything else active. It often decides the charge current.

## 4. Schematic
One page per function, written as code (`schematic.md`). Look at every page picture. Run `sch_build.py drc` and read `build/netlist.txt` pin by pin against the datasheets.

*Gate:* 0 errors, no net with a single pin, every pin of every IC explained.

## 5. Board setup
`setup.json`: outline, holes, cut-outs, keep-outs, layer count, rules, net classes, pairs. Get track widths for pairs from `impedance.py find` with the real stack-up. The owner may have to set the stack-up itself in EasyEDA (Layer manager): the API reads it but the factory order decides it.

## 6. Placement
The part of the job that decides the quality. `placement.md`: write the route plan of every block first, try its loops with `return_path.py draft`, then move the parts. First the surroundings: `fit.json` with the thing the board is mounted on and the case, `fit3d.py room`, look at the height map. `routing.md` has the method. Connectors and mechanical parts first, then the chips, then each chip's small parts in the order of importance: input capacitor, coil, crystal, decoupling, the rest.

*Gate:* `epcb.py netcheck` 0 wrong, `rt.py parts` and `rt.py check` without overlaps, a 3D picture looked at, `fit3d.py` clean. Show the owner the 3D picture unless they told you to go on alone.

## 7. Routing
Block by block: power loops, pairs, fast buses, clocks, audio and sensors, the slow rest, ground vias, planes, stitching. Push and save after every block. Back up the route files before a large change.

At the end the layout walk (`routing.md`): a verdict on the close-up of every chip, plug, coil and transistor.

*Gate:* DRC 0/0, 0 necks, pairs matched, `look.py` without an open routing picture, `layout.py` without an open part.

## 8. Simulate and check
`audit.py`, then `sim.json` with the real scenarios (normal, worst, charging, closed case). Open the `overlay.py` and `fit3d.py` pictures and decide from them. Fix, repeat.

*Gate:* `look.py`: every picture opened and judged since the last change of the board.

## 9. Review
At least one honest review by yourself with fresh eyes, starting from the net list and the pictures, not from your memory. When the owner wants a serious product: a review team in several rounds (`review-team.md`, `review.py`), until a round finds nothing important.

## 10. Finish
Silkscreen: first the free texts (`labels.py texts texts.json`), then the designators (`labels.py plan`, look, `apply --hide`), test points for every rail and bus, board name and revision, polarity and warnings where a hand could do damage. Then the documents from the templates: `docs/bringup.md`, `docs/ordering.md`, `docs/firmware-rules.md` if there is a controller, `HANDOFF.md`. `auto.py release V1` makes the files, checks them again and puts them into one folder.

A tidy silkscreen on a dense board, as an owner asked for it ("the designators hurt the eyes"):
- One letter size (1.0 mm) and two directions, 0 and 90 degrees. Footprints bring 0/90/180/270 and 1.14 mm: that alone makes the mess.
- Chips, connectors, coils, switches, transistors, diodes, crystals carry their names. Small resistors and capacitors only where a whole regular row or column can carry them (termination resistors beside a header). One name among bare neighbours looks like chance: all of a group or none.
- What has no room goes to the document layer, small, on the middle of its part. It is not printed, and the owner still finds every part on the screen.
- Then taste: `plan --doc`, open the picture, write `labels.json` (places given by hand, names to send away), plan again. Partners get the same side (two speaker plugs, two buttons). Two names in one line need 1.5 mm between them, or they read as one word.
- Look at `epcb.py photo top` afterwards. Lines the owner drew on the silkscreen (the outline of a Pi) cut through names; the tool sees them now, the eye saw them first.

## 11. Report
Short, in the owner's language, with pictures. What works on paper, the limits in plain numbers ("3 A continuous with a small fan, 1.5 A in a closed case"), what is not proven, what the owner has to do next. Ordering and paying is the owner's step.

## Working rhythm
- Save in EasyEDA and in git at the end of each step. A session can end at any time.
- Say in one sentence what you are doing when a step takes long.
- Run offline checks in parallel, EasyEDA calls one after another. Typical times: `setup` 15 s, `push` 1 min, `photo` 20 to 60 s per side, `gerber` 15 s, `look.py make` 1 to 3 min, `audit.py` 40 to 90 s. Start the long ones in the background if your shell has a time limit.
- When the owner sends a picture or a doubt, take it seriously first and look at the place. On the board this skill comes from, the owner found real faults that all the scripts had missed.
