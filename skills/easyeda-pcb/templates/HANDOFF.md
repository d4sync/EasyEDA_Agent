# Hand-over: read this first

## State
What is finished, date, DRC result, which files belong to it. What has been proven, what is only calculated, what was never measured.

## Next steps
1.

## How to go on
- Project: `<name>` in EasyEDA Pro. `epcb.py up` finds its window again or opens the file.
- Skill: easyeda-pcb. `auto.py` shows which step is open, `auto.py go` does what can be done alone. Before a change `auto.py begin "what"`, after it `auto.py diff`.
- Backups: `backup/`, back with `auto.py restore <name>`. Review rounds: `docs/review.md`.

## Decided by the owner, do not reopen
-

## Traps of this board
-

## Map
| File | What |
|---|---|
| spec.md | requirements and decisions |
| pages/, placement.json, routes/ | sources of the board |
| sim.json, fit.json | simulation and fit |
| docs/bringup.md | first power-up |
| build/ | made by scripts, can be deleted |
