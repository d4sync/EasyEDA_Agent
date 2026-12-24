# Hand-over: read this first

## State (24 December 2026)
Board V1 is finished in EasyEDA: 50 parts, 4 layers, 36 x 38 mm, DRC 0 errors, 0 unconnected. Gerber files in `build/gerber/`, order files in `build/fab/`.
- **Proven by checks:** connections (DRC, comparison of 232 pins with the page files, separate reading of the Gerber files), spacing, size and free height against battery, display and a supposed case.
- **Only calculated:** currents and voltage drops, temperatures, radio peaks, charge time, impedance.
- **Unknown until a board exists:** antenna range in the case, real temperatures, length of the battery plug, noise. No board has been built, no firmware exists.

## Audit, line by line (24 Dec 2026, `audit.py`)
All checks "ok" except four lines, each judged in its picture:
- labels: C4, SW2 and SW3 have a via hole in one letter, still readable in `photo_top.png`. Nothing to do.
- fit_back: J2 exactly 0.50 mm under the battery, the wanted value. No further part below it.
- fit_front: two solder joints of J1 0.20 mm behind the metal display back. That is why 0.5 mm foam tape is prescribed, cut out at these joints.
- heat: over the limits only in the two still air cases with the radio sending all the time while the cable is in. Firmware rule in spec.md section 7.
- netlist mentions UART_RX and UART_TX with a single pin: they go to test pads, on purpose. Schematic check: 0 errors, 12 warnings (10 library attributes, 2 the same UART nets).

## Next steps
1. The owner decides whether the thickness (about 15 to 16 mm with case) is acceptable.
2. Upload the Gerber zip, `build/fab/bom.csv` and `positions.csv`; compare the rotation of every polarised part in the maker's preview. Impedance option: not needed. Buy the display (ER-TFT013-1) and the cell separately.
3. `docs/bringup.md`, step by step.

## How to go on
- Project `esp32_watch_test`, open in EasyEDA Pro. `epcb.py init esp32_watch_test`.
- Sources: `pages/*.py` (schematic), `placement.json`, `routes/*.py` (every track), `texts.json` (silkscreen), `setup.json` (outline, keep-outs, rules). After a change: `rt.py check`, `epcb.py push`, look at `epcb.py shot`, `audit.py`, `look.py`.
- Backup: git in this folder.

## Traps of this board
- Labels hidden for lack of room: C5, C7, C8, C11, R3, R10, R13, R18, R19. Use `build/fab/assembly.pdf`.
- J2 has no 3D model. It stands in `fit_back.json` under "own"; without that line the tallest part is not checked.
- J3 pin 1 is on the left. The display must be this model; other 24-pin displays have other pins.
- SW2 is also the BOOT button: held during reset, the watch waits for a program.
- Keep all copper out of y below 5.45 (antenna), on every layer.
- Firmware: switch on the pull-ups of IO22 and IO23; rules for radio, motor and charging in spec.md section 7.

## Map
| File | What |
|---|---|
| spec.md | requirements, simulation results, decisions |
| pages/, placement.json, routes/, setup.json, texts.json | sources of the board |
| sim.json | current and heat; radio peaks and charging over time |
| fit_back.json, fit_front.json | fit against battery with case, and display |
| docs/bringup.md | first power-up |
| docs/pictures/ | pictures; `before/` holds the earlier versions |
| docs/looked.md | what was seen in every picture |
| build/ | made by scripts, can be deleted |
