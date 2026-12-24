# Smoke test board

A tiny finished board (USB-C, 3.3 V regulator, LED, header, 40 × 30 mm, 4 layers). Two uses: a complete example of every file format, and the test of the tools after EasyEDA was updated.

`finished/` holds the results of the last good run (net list, board dump, Gerbers, picture, 3D mesh). `selftest.py` uses it to test all offline tools without EasyEDA.

For the test with EasyEDA: copy this folder to an empty place outside the skill, then, with `S` = the skill's `scripts` folder:

```bash
python $S/epcb.py new smoke_test && python $S/epcb.py compat
python $S/sch_build.py p01 && python $S/sch_build.py drc && python $S/epcb.py netlist
python $S/epcb.py import && python $S/epcb.py setup setup.json && python $S/epcb.py place placement.json && python $S/epcb.py netcheck
python $S/rt.py check && python $S/epcb.py push && python $S/epcb.py drc
python $S/epcb.py shot && python $S/epcb.py photo top && python $S/audit.py
```

Expected: every step without errors, DRC 0 errors and 0 unconnected, `audit.py` all "ok" (the LED C72043 may be reported as discontinued: `parts.py stock` finding that is correct). Open the pictures. Delete the scratch project at the end.
