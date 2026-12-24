# Scenarios: from one sentence of the owner to a finished job

The owner says one sentence, you run the whole chain without asking for single steps. `auto.py` is the engine: it knows all steps, does what a script can do, and stops only where thinking, drawing or looking is needed.

```
python $S/auto.py            where are we, which step is open and why
python $S/auto.py go         do everything that can be done alone, stop at the first step that needs you
```

**The loop for every scenario:** `auto.py go` → it stops and says what it needs → do exactly that → `auto.py go` again → until it prints `FINISHED`. Each step is tied to a fingerprint of the files and of the board, so a later change opens exactly the steps it affects, and a session that broke off continues at the right place.

- Exit code 3, "YOUR TURN": your work (write a page, place, route, look at pictures, judge).
- Exit code 1, "STOPPED": a check found a fault. Repair the cause. The same stop twice means that you treat the symptom: look at the place in a picture and read the check's text file.
- `auto.py accept STEP "reason"` is for a "look" that is all right on purpose. Facts (DRC, open nets, wrong nets, the Gerber comparison) cannot be accepted, only repaired.
- Tell the owner in one or two sentences what is going on when a stage is finished or takes long, and go on. Ask only for what `preferences.md` names: order, pay, edit a footprint, delete what is not yours, publish, change the mechanical concept.

## Which scenario?

| The owner says something like | Scenario |
|---|---|
| "make me a board that …", "làm cho mình một mạch …" | 1 new board |
| "continue", "tiếp tục đi", a new session, another account | 2 go on |
| "check this board", "soát lỗi", "is it good?" | 3 check only |
| "check and repair everything", "soát xong sửa hết" | 4 check and repair |
| "route the charger block", "đi dây khối …" | 5 one block |
| "change R5 to …", "this part is sold out" | 6 change a part |
| "replace the whole power supply by …" | 7 replace a block |
| "does it hit the …?", "có bị cấn không", a STEP file | 8 does it fit |
| "let experts argue", "đội agent phản biện" | 9 review team |
| "will it pass EMC?", "it gets hot", "enough current?" | 10 one topic |
| "tidy up the labels", "sửa silk" | 11 silkscreen |
| "give me the files", "xuất gerber" | 12 release |
| a picture, "I think this is wrong here" | 13 the owner doubts |
| "run by yourself, do not wait for me", "tự động chạy" | 14 unattended |

## 1 New board
Folder, `epcb.py new NAME`, `spec.md` from the template, then the loop. Your turns come in this order: spec, pages, datasheet facts, look at the schematic, `setup.json`, `fit.json` (case, neighbours), look at the height map, `placement.json`, look at the placement, routes block by block, `sim.json`, look, answers to the audit, review, silkscreen, documents. Then scenario 12.
*Stop:* `FINISHED`. *Report:* `workflow.md` 11.

## 2 Go on
`HANDOFF.md` first, then `epcb.py up` (finds the window again or opens the project), `auto.py`. The table shows what is open. Trust the table more than a sentence in a document, and the live board more than the table: `go` reads the board again first. If `epcb.py plan` wants to delete or create copper you know nothing about, somebody has worked in EasyEDA: ask, or `auto.py begin` before you overwrite anything.

## 3 Check only (nothing is changed)
Empty folder, `epcb.py init <name>`, `auto.py go`. Without pages and spec the program works in the mode "check of an existing board": it reads, takes the pictures, runs all checks and never writes to the board. Your turns: `power_nets` and `fast_nets`, `fit.json`, `sim.json`, look at all pictures, answer each "look", `docs/report.md`. Method and order of the report: `review-board.md`. Offer the repair at the end, do not start it.

## 4 Check and repair
Scenario 3 up to the report, then for each finding, worst first:
`auto.py begin "finding 3: …"` → repair → `auto.py go` → `auto.py diff` (only the wanted difference) → look at the place. Small repairs that do not touch each other may share one round. After the last one the full audit once more, because a repair is new copper like any other.
*Stop:* no BLOCKER and no MAJOR left, every MINOR repaired or explained. Table for the owner: finding, change, check.

## 5 One block
`rt.py img` of the region → datasheet layout page as a picture → write `routes/<block>.py` → `rt.py check <block>` → picture → improve at least once → `epcb.py push` → `epcb.py shot` → note. Then `auto.py`: the picture tiles that were touched are open again, only those.

## 6 Change a part
1. `parts.py stock` for the new one, and for spares with the same land pattern. Compare the datasheets: pins by **number**, height, ratings, value at the working voltage.
2. `auto.py begin "R5 …"`, change `pages/*.py`, `auto.py go`. A part with the same footprint and symbol is exchanged in place; otherwise the page is built again and the parts go back to their places by themselves.
3. `auto.py diff` must show that part and nothing else. If a pin changed its net, look at the copper there.
4. Simulation inputs and documents: does an old value stand in `sim.json`, `spec.md`, `docs/`? Search for the old number.
"Not fitted" is a change too: `part(..., fit=False)`, plus a line in `docs/ordering.md` that says why.

## 7 Replace a block
Like a small new board inside the old one.
1. Compare first, in numbers at the owner's working point: losses, heat, parts, stock, area, what gets worse. Give a recommendation. If the owner has already decided, build it.
2. `auto.py begin`. New page beside the old one, all facts from the datasheets in the spec.
3. List every net that leaves the block and what hangs on it: levels, currents, order of switching on, control lines, test points, firmware rules.
4. Placement of the block as a whole, `rt.py spot` for single parts, then its routes. Delete the old route file, do not leave dead copper: `rt.py check` and `auto.py diff` show it.
5. All scenarios of `sim.json` again, review round `final`, or `whole` when the block carries the power.

## 8 Does it fit
First time on this computer: `fit3d.py setup` (CAD library, once, about 600 MB; the owner has it already when `doctor.py` says so).
`mechanics.md`. Model or boxes, the case included → `fit.json` → `fit3d.py room` (what height is left where) and `fit3d.py` (what hits) → **open the pictures** → decide. If it hits: move the parts, not the numbers; `rt.py spot W H X Y` lists free places; keep the picture before and after for the owner. Take the whole cluster along, never one part of a loop. Repeat until nothing is red and until the picture, not only the table, looks right.

## 9 Review team, several rounds
`review-team.md`. `review.py` leads through it: start a round → reviewers alone → fight → decide → repair → close → does it need another round? With `"review": "product"` in `pcb.json` that is `whole`, `attack`, `blind`, and `final` after changes.
*Stop:* `review.py` says that the review is finished. Do not go on because the owner likes rounds; do not stop because you are tired of them.

## 10 One topic
| Topic | Chain |
|---|---|
| EMC | `emc_check.py --all`, plane pictures, `calc.py edge` and `emission`, tables of `emc.md`, sources of noise next to cables. Answer with the honest sentence of `emc.md` |
| heat | losses recalculated from the curves, `heat.py` bench and closed case, `overlay.py heat`, then copper, second part, smaller current, holes in the case, in this order. Is the number higher than on their older board? Compare voltages, currents and losses with them |
| current | `flow.py` with the return path and with the busiest via removed, `overlay.py flow` |
| safety of the battery | `blocks.md` Battery, single faults one by one, `transient.py` hot plugging |

## 11 Silkscreen
Last of all, when no part moves any more. `labels.py texts`, `labels.py plan`, look, `apply --hide`, `check`, new photos. The outlines of the parts stay as they are: crowded labels move, footprints are never trimmed.

## 12 Release
`auto.py` must say FINISHED. `auto.py release V1` makes fresh files, checks them once more, and collects them with checksums and documents in `release/`. Read `docs/ordering.md` as if you had to order it yourself. Give the owner the path, the open points and the parts that are nearly sold out. After any later change: a new release, never single files from an old one.

## 13 The owner doubts or sends a picture
Drop nothing, but look **first**: open their picture, find the place (`epcb.py shot L1 x0 y0 x1 y1`), read the copper there. Answer the question in the first sentence: right or not, with the number. If they are right, search the whole board for the same fault, repair all of them (scenario 4), add a check to `selftest.py` or a line to this skill if a script should have found it. If they only asked, answer and change nothing.

## 14 Unattended
Allowed when the owner said so. The loop runs until FINISHED; open questions are decided and written down in the spec under Decisions with the reason, or fought out by reviewers.
- After each stage: save, `HANDOFF.md` current, one sentence to the owner. The session can end at any time.
- Before a risky change `auto.py begin`. If a change makes things worse twice, `auto.py restore`, and think again from the picture.
- Three attempts at the same stop without progress: leave it, write down what was tried, go on with a step that does not depend on it, and report it.
- Slow jobs in the background, offline checks at the same time, EasyEDA calls one after the other.
- Still not allowed: order, pay, publish, footprints, other people's files and windows.
