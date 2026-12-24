# For AI agents

This repository teaches an agent to design and check printed circuit boards in EasyEDA Pro. Everything is in one skill folder: `skills/easyeda-pcb/`.

**If you were asked to make, change or check a board:** read `skills/easyeda-pcb/SKILL.md` first. It says which reference to read for which job. For anything that is more than one step, `references/scenarios.md` has the playbook and `scripts/auto.py go` runs it. This works with any agent that can read files and run Python and a shell; Claude Code finds the skill by itself after `install.ps1` or `install.sh`.

A complete example of a finished board: `examples/esp32_watch/`.

**Work in a separate folder per board**, not inside this repository. The scripts keep their state in the folder that holds `pcb.json`.

**If you were asked to improve this repository:**
- All contact with EasyEDA is in `scripts/epcb.py` and `scripts/js/`. The other scripts are offline and read `build/board.json` and the Gerber files.
- After EasyEDA was updated: `skills/easyeda-pcb/references/easyeda-updates.md`.
- `python skills/easyeda-pcb/scripts/selftest.py` after every change of a script (half a minute, no EasyEDA needed). New check? Add a board with the fault to it.
- Test with `skills/easyeda-pcb/templates/smoke` in an empty folder: `auto.py go` runs all steps on a scratch project. Every command must have run on a real EasyEDA window before you call it done.
- When a real board teaches something new, add it to the matching reference: what happened, why, how to notice it. General lessons only, no private project data, no datasheet PDFs, no STEP models of other makers.
- Keep `SKILL.md` short. Details belong into `references/`.

Official EasyEDA sources: the guide for agents https://prodocs.easyeda.com/docs/cli-for-ai.md, the API https://prodocs.easyeda.com/en/api/reference/pro-api.html, the built-in MCP server `easyeda-pro --mcp stdio`, and always the installed client itself: `easyeda-pro --help`, `easyeda-pro doc api --search <word>`.
