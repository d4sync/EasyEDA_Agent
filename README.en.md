# EasyEDA_Agent

*[Tiếng Việt](README.md)*

A skill and a set of tools that let an AI agent (Claude Code and similar) **design and check circuit boards in EasyEDA Pro by itself**: from the idea through schematic, placement, manual routing and simulation to the Gerber files.

The agent works like a layout engineer. It decides on every track, takes pictures of the board to judge and correct its own work, then proves the result with independent checks. No autorouter.

<p align="center">
  <img src="docs/images/board_3d.png" alt="4-layer board routed by the agent" height="440" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="docs/images/board_thuc_te.png" alt="HAT board mounted on a Raspberry Pi 5 in 3D view" height="440" />
</p>

*A real design made this way: a Raspberry Pi 5 HAT, 86 × 137 mm, 4 layers, 328 parts, with a two-cell charger, USB hub, display, keyboard and audio. Picture from the 3D view of EasyEDA Pro. The board has not been manufactured yet.*

## What it does

| | |
|---|---|
| ![Heat](docs/images/heat.jpg) | ![Current](docs/images/current.jpg) |
| **Temperature** of each part, calculated on the real copper | **Current**, voltage drop, overloaded vias |
| ![Section](docs/images/section.jpg) | ![Routing](docs/images/routing.jpg) |
| **3D collision check** against a computer board, case or cooler (STEP) | **Manual 45° routing**, power areas, thermal vias |

- Schematics from code, LCSC parts with good stock, datasheets downloaded and read.
- Checks: DRC, shorts and opens in the Gerber files themselves, return paths, pairs, impedance, ESD, manufacturability, stock.
- Audits an **existing** board with one command, also boards made without these tools.
- Runs a team of strict reviewer agents who work alone first and then attack each other's findings.
- Stays within the JLCPCB options that cost nothing extra.

## Install

You need [EasyEDA Pro](https://easyeda.com/page/download) 4.1 or newer, [Python](https://www.python.org/downloads/) 3.10 or newer and [Claude Code](https://claude.com/claude-code).

Download this repository, open a terminal in its folder and run

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

macOS and Linux: `sh install.sh` (not tested there yet).

## Use

1. Open EasyEDA Pro.
2. Make an empty folder for the board and start Claude Code in it.
3. Say what you want, for example:

> Make me a smartwatch board with an ESP32 and USB-C charging. Decide everything yourself and report when it is done.

> Check the board that is open in EasyEDA. Change nothing, only report.

> Let a team of PCB experts argue about this layout.

Other agents: tell them to read `AGENTS.md`.

## Good to know

- Simulation results are **calculated, not measured**. Only a lab can confirm that a board passes EMC.
- Look at the board yourself before you order. The agent never orders or pays.
- EasyEDA is updated often. The agent has a compatibility check and a guide for adapting to changes.
- This is not a product of EasyEDA, JLCPCB or LCSC.
