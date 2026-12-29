# EasyEDA Pro for agents

## Official sources
| What | Where |
|---|---|
| Guide of EasyEDA for AI agents | https://prodocs.easyeda.com/docs/cli-for-ai.md |
| API reference | https://prodocs.easyeda.com/en/api/reference/pro-api.html |
| API guide | https://prodocs.easyeda.com/en/api/guide/ |
| Versions of the client | https://prodocs.easyeda.com/en/faq/client-version/ |
| Download | https://easyeda.com/page/download |
| Help pages | https://prodocs.easyeda.com/en/ |

The installed client is the authority, the web pages can be newer or older than it: `easyeda-pro --help`, `easyeda-pro <command> --help`, `easyeda-pro --search <words>`, `easyeda-pro doc api --search <words>`, `easyeda-pro doc api --class-name PCB_PrimitiveVia --method-name create`, `easyeda-pro doc format` for the file format. Short form: `epcb.py api -s via`, `epcb.py api PCB_PrimitiveVia create`. Look functions up, never guess a name.

**Skills of the maker** (https://github.com/easyeda, read the licence of each): `easyeda-schematic-review` (Apache-2.0) is used by `sch_review.py`; `easyeda-cli` (Apache-2.0) explains the command line and its source interface; `easyeda-enhanced-pcb-skill` (Apache-2.0) has rules for the look of tracks, some of them are in `routing.md`. They change often: after an update of EasyEDA look whether they know something new.

## Two ways in
1. **Command line** (what the scripts use): `easyeda-pro open --path file.eprj3`, `session list`, `invoke --session ID --code-file x.js --args '{…}'`. `epcb.py js x.js '{…}'` does the same with the project ids filled in.
2. **MCP server** built into the client: `easyeda-pro --mcp stdio`, or `easyeda-pro --mcp http --port 3030`. Good for exploring from an agent that has no shell. For Claude Code: `claude mcp add easyeda -- easyeda-pro --mcp stdio`. Details: `easyeda-pro --mcp --help`. Do not run bulk edits by both ways at the same time.

PowerShell does not capture the output of `easyeda-pro` in a variable; use a pipe, a file through `Start-Process`, or Bash.

## How the API thinks
- Units mil, y **up**; the scripts convert from mm, y down. Schematic units are 0.01 inch.
- Layers: 1 top copper, 2 bottom copper, 3/4 silkscreen, 5/6 solder mask, 7/8 paste, 11 board outline, 12 all layers, 15 and up inner copper.
- Objects have `getState_X()` and `setState_X()`; bulk work is faster with the static `eda.pcb_PrimitiveVia.getAll()` / `create()` / `modify()`.
- Read `scripts/js/*.js` as working examples: `dump.js` (read everything), `apply.js` (write copper), `sch_page.js` (schematic), `setup.js` (outline, layers, rules).

## Traps
- `ok: true` means that the code ran, not that it did anything. Return a count and check it, then look.
- The time limit of `invoke` stops the waiting, not the code: it may still be writing. Look at the board before you repeat a call.
- One answer holds 8 MB at most (`RESULT_TOO_LARGE`): fetch files in slices, `epcb.grab()`. What a snippet puts on `globalThis` is still there in the next call.
- A creation function may return an object whose data appears only after a wait: use `waitForPersistReady`, `waitForAllDocsConsistent`, `waitForDocumentReady`.
- With the 3D tab in front, PCB edits fail silently. Go back to the PCB tab first (`epcb.py` does).
- After scripted edits EasyEDA keeps old nets and pad boxes. Save, close and reopen the PCB before you trust the DRC. `push` and `drc` do this.
- On reload EasyEDA splits, merges and renames tracks. Never keep ids; compare geometry.
- `sch_SourcePrimitiveComponent.replace` refuses a part whose symbol outline differs by more than 5 % from the present one (REPLACE_REJECTED, seen between two ordinary capacitors, 0805 and 1206). `replace` goes first, before any wire is taken away. If it refuses: take the wires, the flags and the symbol away, add the new part at the same place, connect it, and compare the netlist before and after; the board then sees a removed and a new part, so place it again.
- `rt.py img` draws the copper of the files in `routes/`. When somebody has worked on the board by hand, only `epcb.py shot` or a fresh Gerber shows what is really there. Before anything is pushed, `epcb.py dump` and compare with the state the draft was made from; if the owner has changed that place since, say what would be lost and ask.
- A track with a branch in its middle is cut there the moment it is created. Inside a command group the pieces are lost without an error (seen on 4.1.140: 106 of 2291 tracks). `push` therefore creates tracks outside the group; so undo takes them back one by one, and the way back to the old state is `auto.py restore`.
- The other way round: when a branch is deleted, the two straight pieces left on either side are joined into one track with a NEW id, so a delete list made before misses it and old copper stays on the board without an error. After every partial change read the board again and compare the drawn shapes per net and layer with the plan, not the ids.
- A tiny track that lies completely inside a via (a kink of 0.06 mm between pad and via) gave two "Connection Error" entries on both tracks at the via although everything touched. Let the track run straight into the centre of the via; the error is gone.
- Two overlapping tracks of one net that run side by side less than about 0.05 mm apart are pulled onto one line. `push` then reports one track as missing for ever: put them on the same line in `routes/`.
- A copper area that only touches the edge of a pad counts as open in EasyEDA's DRC although an offline geometry check calls it joined. Let areas reach at least 0.2 mm into the pad.
- Two tracks on top of each other count twice in the pair length.
- Changing pads of a placed part is lost on reload. The footprint would have to be edited, and that needs the owner's yes.
- Fills and pours need closed polygons. A pour does not exist until it is rebuilt.
- Fiducials made of pads can write `NaN` into the paste file; draw them as copper fill with a mask opening. `dfm.py` searches the files for it.
- The DRC is silent about: two pads of the same net touching, a net hanging on a hair of copper, a cut return path, a wrong part value, a missing capacitor, heat. That is what the other checks are for.
- A rule preset returned by `getRuleConfiguration` has no per-layer tables; load it into the current configuration first, then change that.
- Region names come back empty: recognise regions by their shape.
- `createProject` in an empty window writes the file but does not open it.
- When EasyEDA becomes very slow: save, close only the window you opened yourself, open it again, `epcb.py init`.

## Manners
Windows the user opened are theirs: do not close or kill them (`session list` shows the origin). Close your own with `easyeda-pro session close --session ID --destroy`. Do not write `.eprj3`, `.epcb2`, `.esch2` files; the client also offers this way, but a mistake there damages the project without a warning. Do not change the user's personal or system libraries. Make a copy of the project before the first edit of a board you did not create.
