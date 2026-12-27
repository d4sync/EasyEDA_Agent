# Self-review: what is still difficult or wrong in this skill

A working list for the agent that uses the skill. Add a line as soon as something costs time or misleads you; repair it when the board allows; move it to "Repaired" only after `selftest.py` and the step itself ran on a real EasyEDA window. General lessons only: no project names, no private data.

How to judge an entry: **A** can give a wrong board or lose work, **B** costs time or a detour, **C** comfort.

## Open
| # | Weight | What happened | Why | Idea |
|---|---|---|---|---|
| 1 | B | the stack-up can be compared, but not set by a script | the functions that write it are marked alpha in 4.1.140 | look again after an update; until then the owner chooses it in the layer manager |
| 2 | B | `sch_review.py` misses wrong values: a boost converter whose divider gave 2.5 V instead of 15 V passed | the rules know names and connections, no datasheets | a table of feedback voltages per part number, so that `calc.py` can check every divider of the net list |
| 3 | C | an interrupted `push` is taken back only when the snippet itself throws; when the window dies the group stays open | the group belongs to the window | after a crash: `epcb.py plan`, then `push` again repairs the rest |

## Repaired
| Date | What |
|---|---|
| 2026-12-28 | `auto.py begin` made a backup without the EasyEDA project when `pcb.json` has no `file`: the project is now exported through the API, in slices, because one answer may hold 8 MB at most |
| 2026-12-28 | a DRC that EasyEDA could not finish looked like a pass: `epcb.py drc` now stops with "NOT a pass" |
| 2026-12-28 | `push` runs in one command group: one step for undo, rolled back as a whole when the snippet breaks off |
| 2026-12-28 | `epcb.py find [--stock]`: many searches in one call, sorted by stock |
| 2026-12-28 | "not sold at LCSC" and "no connection" are two different messages in `parts.py stock` |
| 2026-12-28 | "gave no JSON" says what may have happened, questions are asked once more |
| 2026-12-28 | the smoke template has a `spec.md`, so the chain does not stop at its first step |
| 2026-12-28 | `epcb.py stackup` compares EasyEDA's layers with those of the calculations; `epcb.py mark` shows a place on the owner's canvas |
| 2026-12-28 | EasyEDA's own circuit rules are a step of the chain (`sch_review.py`) |
