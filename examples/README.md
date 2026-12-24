# Example: ESP32 watch

`esp32_watch/` holds the sources of a complete board that an agent made with this skill in one session, without help: 36 x 38 mm, 4 layers, 50 parts, routed by hand. It was the trial of the package, and its findings went back into the tools.

What to look at: `spec.md` (how decisions are written down), `pages/*.py` (schematic), `placement.json`, `routes/*.py` (every track with its reason), `sim.json` (current, heat, behaviour over time), `fit_*.json` (battery, display and case as boxes), `docs/looked.md` (one line per picture: what was seen, what was decided), `docs/pictures/`.

**Calculated and checked, never built.** DRC 0 errors, 0 unconnected. No board has been measured, there is no firmware. Limits are in `HANDOFF.md`: with the radio sending all the time while charging in a closed case it gets too hot, so the firmware has to prevent that. Do not order it without your own review.

Not included: datasheets of the makers, Gerber files, 3D models, some of the pictures named in the documents.
