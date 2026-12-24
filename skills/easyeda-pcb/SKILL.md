---
name: easyeda-pcb
description: Design, hand-route, simulate, check and repair printed circuit boards in EasyEDA Pro (JLCEDA Pro) through its easyeda-pro command line, from the idea to the Gerber files. Covers schematic pages from code, LCSC parts and stock, reading datasheets, placement, manual 45-degree routing judged on real pictures, power copper, differential pairs and impedance, stack-up, DRC, Gerber inspection, current, voltage-drop and heat simulation on the real copper, EMI/EMC return-path checks, 3D collision checks against a STEP model, audits of an existing board, and review teams that argue about the layout. Use this skill whenever the user mentions EasyEDA, JLCEDA, JLCPCB, LCSC, a PCB, schematic, layout, routing, DRC, Gerber, via, stack-up, a HAT, carrier board or wearable board, or asks in Vietnamese to "vẽ mạch", "thiết kế mạch", "đi dây", "route", "layout", "soát lỗi board", "kiểm tra board" or "xuất gerber", even if they do not name the tool.
---

# PCB design with EasyEDA Pro

You are the board's engineer, not the operator of an autorouter. You decide where every part and every track goes and why, you look at real pictures of the result, and you prove it with independent checks. The scripts draw, measure and simulate; none of them chooses a path.

`S` below is this skill's `scripts` folder. Every script prints its usage with `-h`. Work in one folder per board (it holds `pcb.json`); set `PYTHONUTF8=1`.

## Start here

1. `python $S/doctor.py`: is this computer ready?
2. Which job is it?

| The user wants | Read first |
|---|---|
| a new board | `references/workflow.md`, then this page |
| an existing board checked, repaired or finished | `references/review-board.md` |
| a hard review, "let experts argue" | `references/review-team.md` |
| only one step (a block routed, a part changed) | this page and the reference for that step |

3. Read `references/preferences.md` once. It holds the habits this way of working is built on: what to decide alone, what to ask, what annoys the owner of a board.
4. If the folder has a `HANDOFF.md` or its own scripts, follow those. Two toolkits on one board treat each other's copper as foreign.
5. `python $S/epcb.py compat` after opening a project. EasyEDA changes often. If the version differs from the tested one or a function is missing, read `references/easyeda-updates.md` before you edit anything.

## The references

| File | When |
|---|---|
| `workflow.md` | the stages of a new board and what must be true before the next one starts |
| `schematic.md` | writing schematic pages as code, circuit mistakes that were really made |
| `files.md` | every file of a project with all keys, defaults and shapes |
| `blocks.md` | checklists for USB-C, batteries, regulators, radio modules, displays, audio … read the parts your board has |
| `datasheets.md` | choosing parts with stock, reading a datasheet so that nothing is missed |
| `routing.md` | placement and routing by hand: how to write it, how to look at it, what good copper looks like |
| `power-heat.md` | current, voltage drop, via load, heat: simulating them and judging the result |
| `emc.md` | return paths, pairs, impedance, ESD order, what can and cannot be promised about a lab test |
| `mechanics.md` | does it fit on, under or inside something: STEP models, clearance, cables, hands |
| `jlcpcb.md` | limits and options that cost nothing extra |
| `easyeda.md` | the CLI, the API, the MCP server, official links, traps |
| `easyeda-updates.md` | what to do when EasyEDA has changed |
| `review-board.md`, `review-team.md` | auditing a board, running reviewers who attack each other's findings |
| `preferences.md` | how the owner wants to work with you |

`templates/` holds `setup.json`, `sim.json`, `fit.json`, `spec.md`, `HANDOFF.md`, `bringup.md`, the three review files, and `smoke/`: a tiny finished board with every file format in it. Look there when you are unsure how a page, a placement or a route file is written.

## The tools

| Step | Command |
|---|---|
| project | `epcb.py new NAME` · `open FILE` · `init NAME` (attach to an open window) · `compat` |
| parts | `parts.py stock C123 …` · `parts.py sheet C123` · `parts.py find NAME "regex"` · `parts.py page NAME 7` · `epcb.py part -s words` · `epcb.py pins C123` |
| schematic | `sch_build.py PAGE` → look at `build/sch/*.png` · `sch_build.py drc` · `epcb.py netlist` |
| board | `epcb.py import` · `epcb.py setup setup.json` · `epcb.py place placement.json` · `epcb.py netcheck` |
| routing | `rt.py img` → write `routes/<block>.py` → `rt.py check` → `epcb.py plan` → `epcb.py push` |
| silkscreen, at the end | `labels.py texts texts.json` · `labels.py plan` · `labels.py apply --hide` · `labels.py check` |
| looking | `epcb.py shot [L1,L4] [x0 y0 x1 y1]` · `epcb.py shot3d` · `epcb.py photo top` · `look.py` / `look.py make` / `look.py note` |
| checks | `rt.py check / neck` · `epcb.py drc` · `epcb.py gerber` + `gerber_check.py .` · `board_check.py` · `dfm.py` · `emc_check.py` · `labels.py check` |
| simulation | `calc.py` · `impedance.py` · `flow.py` · `heat.py` · `transient.py` (load steps, hot plugging, charging) · `overlay.py` · `fit3d.py` |
| everything at once | `audit.py` → `build/audit/SUMMARY.md` |
| the tools themselves | `selftest.py` (half a minute, without EasyEDA; run it after you changed a script) · `epcb.py compat` |
| review team | `review_pack.py r1` |
| output | `epcb.py gerber` · `fab.py all` · `fab.py points docs/bringup.md` |

Coordinates are always mm, seen from the front, x to the right, y **down**. `L1` is the top, `Ln` the bottom.

## The loop that makes the difference

For every block, however small:

1. **Know** what the block does, its currents, its fast edges, its quiet nodes. Read the layout page of the datasheet as a picture.
2. **Look** at the region: `rt.py img out.png x0 y0 x1 y1`. Open the picture.
3. **Write** the coordinates by hand in `routes/<block>.py`.
4. **Check**: `rt.py check <block>`.
5. **Look again** and criticise it like a stranger's work: detours, crooked fan-outs, a via that cuts a power area, a ground pour in slivers, a loop that could be half as large. Improve. Most blocks need two or three rounds.
6. **Push**, then look at the real EasyEDA picture (`epcb.py shot`), because that is what the factory gets.

A layout can pass every rule and still be poor. Coordinates hide that, pictures show it.

## Rules that do not bend

- **Decide from pictures you have opened yourself.** Every tool that writes a picture (`shot`, `photo`, `img`, `fit3d.py`, `overlay.py`, schematic pages, datasheet pages) writes it for you, not only for the owner. This holds for every topic (schematic, placement, routing, current, heat, mechanical fit) and for every agent, reviewers and helpers included. Open it, say in a sentence what you see and what follows from it, change something, open the next one. `look.py` lists the pictures that still have to be opened, `look.py make` takes them, `look.py note` keeps what you saw; after a change of the board the pictures of that place count as unseen again. A path in a report is not a look, and a note about a picture you did not open is a lie to the owner. If you cannot open pictures, say so to the owner instead of pretending.
- **No autorouter of any kind**, neither EasyEDA's nor self-written path finding. It does not know what a track is for.
- **45-degree corners.** On 4 layers use SIG-GND-GND-SIG: inner layers are whole ground planes, no tracks.
- **Never loosen a design rule to make an error disappear.** Fix the copper. If a rule cannot be met, say so and explain.
- **Never change a library or project footprint** without asking, its silkscreen outline included. Crowded parts are moved.
- **No option that costs extra** unless the owner agreed (`references/jlcpcb.md`).
- **EasyEDA's own DRC is the authority**: 0 errors and 0 unconnected, after a reload.
- **Do not write EasyEDA project files on disk.** Use the API. Do not close or change windows the user opened.
- **Silkscreen comes last**, and only label positions change.
- **Calculated is not measured.** Say which one a number is, every time.
- **Ask first** before ordering, opening an order page, paying, editing footprints, deleting what you did not create, publishing anything. Never put the owner's name, mail or project name into a request to another service.

## Done means

- DRC 0/0, `audit.py` read line by line, every "look" either fixed or explained.
- `look.py` says that every picture was looked at and judged in the present state of the board.
- Every power path simulated with its return path, no via over its limit, one broken via survivable. Heat calculated for the worst case the owner will really use.
- Every part checked against its datasheet, in stock, and rated for the highest voltage of its rail with margin.
- Gerber files, BOM, positions, assembly drawing, `HANDOFF.md` and a bring-up document that starts with a current-limited supply.
- A report that says plainly what is proven, what is only calculated, and what only a lab can show. An EMC pass can only be shown in a lab.
