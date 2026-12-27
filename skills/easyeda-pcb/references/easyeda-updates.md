# When EasyEDA has changed

EasyEDA Pro is updated often, sometimes with changed function names, formats or behaviour. These tools were tested with the version named in `epcb.py` (`TESTED`). Another version usually works. This page is how to find out and how to adapt.

**Tools or EasyEDA?** `selftest.py` runs every offline tool on a stored board, without EasyEDA. If it passes and a step still fails, the interface to EasyEDA has changed: continue here. If it fails, repair that script first.

## Every time you open a project
`python $S/epcb.py compat` prints the running version and checks that every API function the scripts use still exists.

| Result | Do |
|---|---|
| same version, 0 missing | go on |
| other version, 0 missing | do the smoke test below once, then go on |
| functions missing | adapt the scripts first (below), then the smoke test |

## Smoke test (about ten minutes, on a scratch project, never on the owner's board)
Quickest way: copy `templates/smoke` into a new empty folder, `epcb.py new smoke_test`, then `auto.py go` until it asks you to look at pictures: it calls every step that touches EasyEDA. By hand: `epcb.py new smoke_test`, then `sch_build.py`, `netlist`, `import`, `setup`, `place`, `netcheck`, `push`, `drc`, `gerber`, `gerber_check.py .`, `shot`, `shot3d`, `save`. After each command check the *effect*: read back, count, look at the picture. A function that still exists can behave differently, and `ok: true` will not tell you.

## Adapting
1. Find the replacement in the client itself: `easyeda-pro doc api --search <words>`, `epcb.py api <Class>`. Then the guide https://prodocs.easyeda.com/docs/cli-for-ai.md and the API pages. The remarks in the API text name changes ("REFACTOR since v4.1.68").
2. Try the new call in a five-line snippet with `epcb.py js try.js` on the scratch project and print what comes back.
3. Change the snippet in `scripts/js/`. All contact with EasyEDA is in that folder and in `epcb.py`; the offline tools only read `build/board.json` and the Gerber files, so they keep working as long as `dump.js` writes the same fields.
4. Run `compat` and the smoke test again. When everything passes, set `TESTED` in `epcb.py` to the new version and add a line to the table below.

If the Gerber export changes (new aperture type, other file names), `copper.py`, `dfm.py` and `gerber_check.py` stop with a message that names the unknown thing. Teach them the new form; do not skip the check.

If something cannot be done by the API any more, tell the owner exactly which click is needed and go on after they did it. Do not fall back to writing project files.

New abilities are worth a look too: search the API for simulation, length tuning, differential pairs, 3D, export. The makers add things that these scripts now do by hand. Use them when they are reliable, except the autorouter.

## History
| Date | Version | What had to change |
|---|---|---|
| 2026-12 | 4.1.128 | first version, all commands ran |
| 2026-12-28 | 4.1.140 | nothing broke: all functions there, smoke test from the pages to the STEP file without errors. New and used now (all since 4.1.93, marked beta): command groups with rollback, state of the DRC, `getStackup`, marks on the canvas, interactive BOM and IPC-D-356 export. New and not used: autorouter and autolayout (rule of this skill), PCB source interface (alpha), functions that write the stack-up (alpha), functions that place orders (only the owner orders) |
| 2026-12 | 4.1.128 | the schematic check works only while a schematic page is in front (`sch_drc.js` opens one). A part is exchanged with `replace`, which refuses when the new symbol has another shape; `updateAttribute` changes only position and visibility, `update` the values, always all properties at once |
