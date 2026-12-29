# Self-review: what is still difficult or wrong in this skill

A working list for the agent that uses the skill. Add a line as soon as something costs time or misleads you; repair it when the board allows; move it to "Repaired" only after `selftest.py` and the step itself ran on a real EasyEDA window. General lessons only: no project names, no private data.

How to judge an entry: **A** can give a wrong board or lose work, **B** costs time or a detour, **C** comfort.

## Open
| # | Weight | What happened | Why | Idea |
|---|---|---|---|---|
| 1 | B | the stack-up can be compared, but not set by a script | the functions that write it are marked alpha in 4.1.140 | look again after an update; until then the owner chooses it in the layer manager |
| 2 | B | `sch_review.py` misses wrong values: a boost converter whose divider gave 2.5 V instead of 15 V passed | the rules know names and connections, no datasheets | a table of feedback voltages per part number, so that `calc.py` can check every divider of the net list |
| 3 | C | an interrupted `push` is taken back only when the snippet itself throws; when the window dies the group stays open | the group belongs to the window | after a crash: `epcb.py plan`, then `push` again repairs the rest |
| 4 | A | a flat cable connector with contacts on the wrong side passed every check: footprint, net names and pin order were right | nothing in the files says on which face of the cable the contacts lie | for every flat cable: write down the way of the cable (which face looks at the board at each end), the cable type (same side / opposite sides) and the contact side of the socket before choosing the number |
| 5 | B | connectors of one family from different makers number their pins from opposite ends; the pin numbers in a library may differ from those of the maker's drawing | library parts are drawn by different people | compare the pad positions of `epcb.py pins` with the drawing for every plug, jack and socket, also after swapping one number for another |
| 6 | B | EasyEDA calls that were cut off by a short time limit leave the window busy, the next call fails | the client goes on working | run long steps in the background, strictly one after the other |
| 7 | B | the preview of a placement (flat, 3D, spacing, trial routes) exists only as project scripts | written while a board was in work | make it a general `place.py` with a test on the smoke board |

## Repaired
| Date | What |
|---|---|
| 2026-12-28 | two loops with the same name overwrote each other's job in `return_path.py` ("NOT CALCULATED: SyntaxError"): repeated names are numbered now |
| 2026-12-28 | `placement.md`: shared copper, few agents at a time, saving after each round |
| 2026-12-28 | the way back of the current was only judged by rules: `return_path.py` now solves it, on Gerber files and on drafts, and keeps a record with pictures |
| 2026-12-28 | placement had half a page: `placement.md` with route plan, trial and team |
| 2026-12-28 | nets that differ only in letter case (`3v3` and `3V3`) are one net in the schematic but two on the board, so parts sit there without supply and the net list comparison is silent: `epcb.py netcheck` now reports them and also compares pages that were drawn by hand |
| 2026-12-28 | several differential pairs with the same name in `setup.json`: EasyEDA made only the first and answered "returned false"; `epcb.py setup` now names the double ones before it starts |
| 2026-12-28 | the API gives some library pads with one side in mm and the other in mil: a shell pin of a USB-C socket looked 0.03 mm wide, clearance and copper checks around it were wrong; the pad's own box now decides |
| 2026-12-28 | schematic pictures come in slices, large pages no longer break the answer limit |
| 2026-12-28 | `auto.py begin` made a backup without the EasyEDA project when `pcb.json` has no `file`: the project is now exported through the API, in slices, because one answer may hold 8 MB at most |
| 2026-12-28 | a DRC that EasyEDA could not finish looked like a pass: `epcb.py drc` now stops with "NOT a pass" |
| 2026-12-28 | `push` runs in one command group: one step for undo, rolled back as a whole when the snippet breaks off |
| 2026-12-29 | that command group lost 106 of 2291 tracks on a large board; tracks and pours are created outside it now. Proven on that board with a version without any group; the mixed version has only been checked for syntax |
| 2026-12-28 | `epcb.py find [--stock]`: many searches in one call, sorted by stock |
| 2026-12-28 | "not sold at LCSC" and "no connection" are two different messages in `parts.py stock` |
| 2026-12-28 | "gave no JSON" says what may have happened, questions are asked once more |
| 2026-12-28 | the smoke template has a `spec.md`, so the chain does not stop at its first step |
| 2026-12-28 | `epcb.py stackup` compares EasyEDA's layers with those of the calculations; `epcb.py mark` shows a place on the owner's canvas |
| 2026-12-28 | EasyEDA's own circuit rules are a step of the chain (`sch_review.py`) |
| 2026-12-29 | `labels.py plan --doc / apply --doc`: tidy names on a dense board, the rest on the document layer; `labels.json` for places by hand; names crossing drawn silkscreen lines are found; only changed labels are written |
