# Checking a board that already exists

For a board made with these tools, or by anybody else in EasyEDA Pro. The first pass changes nothing on the board.

## 1. Attach
The owner opens the project, or you do with `epcb.py open FILE`. Make an **empty folder** for your work and run `epcb.py init <part of the name>` there, then `epcb.py compat`. If you will edit later: have the owner make a copy of the project first (or make one with "Save as").

## 2. Learn what the board is
`epcb.py dump`, `epcb.py netlist`, `epcb.py photo top`, `epcb.py photo bottom`. Read the netlist completely. Draw the power tree and list: fast nets, connectors, high currents, parts that get hot. Ask the owner only what the files cannot tell: what it is used for, what is already built, what went wrong, what must not change.

Fill in `pcb.json`: `power_nets`, `fast_nets`, `esd`, `stackup`, `rules` (take the values from EasyEDA's rule dialog; stricter is fine, looser is not). Write `sim.json` with the real currents, `fit.json` if it mounts on something.

## 3. One command
`auto.py go` leads through all of this and stops where you are needed. The check itself:

`audit.py`. It reads the board, runs the DRC, exports Gerbers, then runs all offline checks at the same time and writes `build/audit/SUMMARY.md`:

| Check | Finds |
|---|---|
| drc | EasyEDA's own rules, unconnected pins |
| gerber_net | shorts, open nets and necks in the files the factory gets, independent of EasyEDA |
| copper | copper share per layer, floating copper |
| facts | pair lengths, via sizes that cost extra, vias in small pads, doubled tracks |
| neck | nets hanging on less copper than planned |
| emc | missing ground under fast tracks, missing ground vias, gaps in the edge fence, ESD order |
| dfm | smallest gaps, mask bridges, paste on big pads, ink on pads, parts too close, broken numbers in the files |
| labels | unreadable or misplaced designators |
| stock | parts that are discontinued or hard to buy |
| current, heat | voltage drop, overloaded vias, bottlenecks, temperature |
| fit | collision with the thing it mounts on |

Read every text file, not only the summary. "look" is a question, not a finding: go to the place in a picture and decide. Side buttons and edge connectors, for example, have pads near the edge on purpose.

The drc step saves and reloads the PCB document. If the owner does not want that either, run `epcb.py dump`, `epcb.py gerber`, `epcb.py netlist` and then `audit.py --offline`.

## 4. What no script sees
- The circuit: `schematic.md` "Check before you go on", every IC against its datasheet.
- The look: `look.py make` takes real pictures of every area on every outer layer, the inner layers, both 3D sides, current, heat and mechanical fit. Open each one with the questions of `routing.md`, `power-heat.md` and `mechanics.md`, and keep what you saw with `look.py note`. On somebody else's board this list is also the proof for the owner that you really looked.
- The use: what happens at power-up, with an empty battery, with a wrong plug, with no firmware, when a cable is pulled.

## 5. Report
Sort by damage, not by the order of discovery:
**BLOCKER** (will not work, or can hurt somebody) · **MAJOR** (will fail for some users, or fail a test) · **MINOR** (costs quality) · **note**.
For each: place (x, y, layer), picture, evidence with number or datasheet page, what happens if nothing is done, the smallest fix. Then list what is good and what you could not check. A short honest list beats a long one: every false alarm costs the owner's trust.

## 6. Repair
Only after the owner said yes, or if repair was the order. On a board with foreign copper `epcb.py push` keeps every track it did not create, so remove the replaced pieces deliberately: list them first, `auto.py begin "…"`, delete, push, DRC, look, `auto.py diff`. After every repair run the full audit again, because a fix is new copper like any other. Finish with a short table: finding, change, check.
