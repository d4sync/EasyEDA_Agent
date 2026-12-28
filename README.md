<div align="center">

# EasyEDA_Agent

**Let an AI agent design and check circuit boards in EasyEDA Pro — with no autorouter.**

<p>
  <img src="https://img.shields.io/badge/EasyEDA%20Pro-4.1%2B-2f6feb?style=flat-square" alt="EasyEDA Pro 4.1+" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Agent-Claude%20Code-d97757?style=flat-square" alt="Claude Code" />
  <img src="https://img.shields.io/badge/Routing-Manual%2045%C2%B0-1f883d?style=flat-square" alt="Manual 45° routing" />
</p>

**English** · [Tiếng Việt](README.vi.md)

<p>
  <a href="#what-it-does">What it does</a> ·
  <a href="#workflow">Workflow</a> ·
  <a href="#install">Install</a> ·
  <a href="#use">Use</a> ·
  <a href="#good-to-know">Good to know</a>
</p>

<br />

<p>
  <img src="docs/images/board_3d.png" alt="4-layer board routed by the agent" height="340" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="docs/images/board_thuc_te.png" alt="HAT board mounted on a Raspberry Pi 5 in 3D view" height="340" />
</p>

<sub><em>A real design made this way: a Raspberry Pi 5 HAT, 86 × 137 mm, 4 layers, 328 parts — two-cell charger, USB hub, display, keyboard and audio.<br />Pictures from the 3D view of EasyEDA Pro. The board has not been manufactured yet.</em></sub>

</div>

<br />

> A skill and a set of tools that let an AI agent (Claude Code and similar) handle the full PCB design flow in EasyEDA Pro: from the idea through schematic, placement, manual routing and simulation to the Gerber files. The agent works like a layout engineer — deciding every track, taking pictures of the board to inspect and fix its own work, then proving the result with independent checks.

## What it does

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/heat.jpg" alt="Temperature analysis" /><br />
      <strong>Part temperatures</strong><br />
      <sub>Calculated on the real copper of the board</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/current.jpg" alt="Current and voltage drop analysis" /><br />
      <strong>Current &amp; voltage drop</strong><br />
      <sub>Flags weak paths and overloaded vias</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/section.jpg" alt="3D collision check" /><br />
      <strong>3D collision check</strong><br />
      <sub>Matches against a host board, case or cooler (STEP)</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/routing.jpg" alt="Manual 45-degree routing" /><br />
      <strong>Manual 45° routing</strong><br />
      <sub>Clean power areas and thermal vias</sub>
    </td>
  </tr>
</table>

<br />

| Area | Capabilities |
| :--- | :--- |
| **Layout first** | Position, copper, EMI/EMC, current, voltage and heat come before everything else: a written verdict for every chip, plug, coil and transistor, given on its real close-up. |
| **Fits before it is routed** | A height map of the free space below the case and above the thing it is mounted on, made before the parts are placed; real 3D collision check after it. |
| **Schematics &amp; parts** | Schematics from code, well-stocked LCSC parts, datasheets downloaded and read. |
| **Placement drafts** | Variants and blocks are tried outside EasyEDA: clean picture tiles to look at, hand-drawn trial copper, checks, current loops there and back, blocks from several agents merged into one. |
| **Independent checks** | DRC, shorts and opens directly in the Gerber files, return paths, differential pairs, impedance, ESD, manufacturability, stock. |
| **Existing board audit** | Audit any open board with one command — including boards made without these tools. |
| **Multi-agent review** | Runs a team of strict reviewer agents who work independently first, then challenge each other's findings, in several rounds until nothing important is left. |
| **Runs by itself** | From one sentence the agent works through all steps, knows which ones to repeat after a change, and keeps backups and a before/after comparison. |
| **Fab rules** | Stays within the JLCPCB options that cost nothing extra. |

## Workflow

<div align="center">

`Idea` &nbsp;→&nbsp; `Schematic & LCSC` &nbsp;→&nbsp; `Placement` &nbsp;→&nbsp; `Manual 45° routing` &nbsp;→&nbsp; `Sim & Checks` &nbsp;→&nbsp; `Gerber`

</div>

## Install

**Requires:** [EasyEDA Pro](https://easyeda.com/page/download) (`4.1+`) · [Python](https://www.python.org/downloads/) (`3.10+`) · [Claude Code](https://claude.com/claude-code)

Download this repository, unzip it and **double-click `install.bat`**. Or open a terminal in its folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

<details>
<summary>macOS / Linux</summary>

```sh
sh install.sh
```

<sub>Note: not tested on these two platforms yet.</sub>

</details>

## Use

1. Open **EasyEDA Pro**.
2. Create an **empty folder** for the board and start **Claude Code** inside it.
3. Describe what you want in plain words:

| Goal | Example prompt |
| :--- | :--- |
| **Design from scratch** | *"Make me a smartwatch board with an ESP32 and USB-C charging. Decide everything yourself and report when it is done."* |
| **Audit an existing board** | *"Check the board that is open in EasyEDA. Change nothing, only report."* |
| **Change one part** | *"U3 is sold out, find a replacement and swap it for me."* |
| **Will it fit?** | *"Here is the STEP file of the case and the Raspberry Pi. Place the parts so that nothing touches."* |
| **Expert review debate** | *"Let a team of PCB experts argue about this layout."* |

> **Using another agent?** Tell it to read [`AGENTS.md`](AGENTS.md).

## Good to know

> [!IMPORTANT]
> - Simulation results are **calculated, not measured**. Only a lab can confirm that a board passes EMC.
> - **Review the board yourself before ordering.** The agent never orders or pays.
> - EasyEDA is updated often; the repo includes a compatibility check and a guide for adapting to changes.
> - This is not an official product of EasyEDA, JLCPCB or LCSC.
