# Smoke test board

A tiny finished board (USB-C, ESD protection, 3.3 V regulator, LED, header, 40 × 30 mm, 4 layers) that went through all steps of `auto.py` and through four review rounds. Two uses: a complete example of every file format, and the test of the tools after EasyEDA was updated.

`finished/` holds the results of the last good run (net list, board dump, Gerbers, picture, 3D mesh). `selftest.py` uses it to test all offline tools without EasyEDA.

For the test with EasyEDA: copy this folder to an empty place outside the skill, then, with `S` = the skill's `scripts` folder:

```bash
python $S/epcb.py new smoke_test && python $S/epcb.py compat
python $S/auto.py go
```

`auto.py go` calls every step that talks to EasyEDA and stops where you have to look at pictures. Copy the keys `rules`, `power_nets`, `fast_nets` and `esd` from `finished/pcb.json` into the new `pcb.json` first. For a pure test of the tools the steps that only ask for documents may be left open: the single commands are `sch_build.py update`, `epcb.py import / setup setup.json / place placement.json / push / drc / gerber / photo top / step`, `labels.py texts texts.json`, `audit.py`.

`auto.py go` also stops at steps that want documents or a judgement. For a pure test of the tools answer them with `auto.py accept STEP "test of the tools"`, or run the commands one by one: `sch_build.py p01`, then `epcb.py netlist`, `import`, `setup setup.json`, `place placement.json`, `netcheck`, `push`, `drc`, `shot`, `gerber`, `photo top`, `step`, `save` (about four minutes).

Expected: every step without errors, DRC 0 errors and 0 unconnected, `audit.py` all "ok". Open the pictures and compare them with `finished/shots/photo_top.png`. Delete the scratch project at the end.
