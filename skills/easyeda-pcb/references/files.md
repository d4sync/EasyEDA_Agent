# The files of a board project

All sources are small text files, so they can be compared, backed up and rebuilt. Everything under `build/` is made by scripts and can be deleted.

| File | Written by | Holds |
|---|---|---|
| `pcb.json` | `epcb.py new / init / setup`, you | which project and window, rules, names of special nets |
| `pages/<name>.py` | you | one schematic page (`schematic.md`) |
| `parts.json` | you | LCSC codes for R and C values missing in the built-in table: `{"R": {"4.99k": "C…"}, "C": {}}` |
| `setup.json` | you | outline, holes, cut-outs, keep-outs, layers, rules, net classes, pairs |
| `loops.json` | you | current loops for `return_path.py`: source pads, parts that close the loop, limits (inductance, area, voltage drop), and what was seen on each picture; keys in its `-h` |
| `drafts/<name>/placement.json`, `copper.json` | you, `draft.py` | a placement draft with its trial copper: `{"items": [["track", net, "L1", width, [[x, y], …]], ["via", net, x, y, hole, diameter], ["area", net, "L4", [[x, y], …]]]}`; beside them `drafts/blocks.json` (`{"BLOCK": ["U1", …]}`), `shared.json` (copper of several blocks), `heights.json` |
| `placement.json` | you | `[["U1", x, y, rotation, "top"], …]`, mm |
| `labels.json` | you, optional | names on the silkscreen by hand, for `labels.py plan --doc`: `{"fixed": {"R711": [x, y, 0 or 90]}, "doc": ["C305"]}`, centre of the text in mm. Keep the clear circle of fiducials free |
| `routes/<block>.py`, `routes/ORDER` | you | the copper (`routing.md`) |
| `docs/accepted.md` | `auto.py accept` | what was left as it is on purpose, and why; valid for one result only |
| `docs/review.md`, `reviewers.json` | `review.py close`, you | record of the review rounds; your own reviewers, same form as `templates/reviewers.json` |
| `backup/` | `auto.py begin` | sources and project before each change |
| `release/` | `auto.py release` | the files for the order, one folder per release, with checksums |
| `docs/looked.md` | `look.py note` | what was seen in each picture, and for which state of the board |
| `sim.json` | you | scenarios for current, losses and cases for heat, load steps and charging over time (`power-heat.md`) |
| `fit*.json` | you | the thing the board is mounted on and the case, one file per side (`mechanics.md`) |
| `bend.json` | you | variants of screws and ribs, pressed places, force, for `bend.py` (`mechanics.md`) |
| `docs/layout.md` | `layout.py` | what was measured at each chip, plug, coil, transistor, and your verdict on its close-up |
| `spec.md`, `HANDOFF.md`, `docs/` | you | for people and for the next session |
| `build/board.json` | `epcb.py dump` | the live board as every offline tool sees it: dump again after each change made in EasyEDA |

## pcb.json, all keys

```json
{
 "name": "…", "project": "…", "pcb": "…", "schematic": "…", "session": "…",
 "power_nets": ["VBUS", "3V3"],
 "ground_nets": ["AGND"],
 "fast_nets": ["^USB_", "^SPI_SCK$"],
 "esd": [{"net": "USB_DP", "connector": "J1.A6", "clamp": "D1.1", "chip": "U1.12"}],
 "stackup": "JLC04161H-3313",
 "mode": "design", "review": "small", "file": "…",
 "rules": {"clearance": 0.15}
}
```

- The first line is filled in by `new` or `init`. When EasyEDA was restarted the session is gone: `epcb.py up` finds the window again or opens `file` (the scripts also do it by themselves).
- `power_nets` get power flags in the schematic, `ground_nets` are further grounds next to `rules.plane_net`.
- `fast_nets` (regular expressions) and `esd` are for `emc_check.py`.
- `mode`: `design` (own board, all steps) or `audit` (somebody else's, only read). Without it `auto.py` decides from the files.
- `review`: `small` (one round over the whole board) or `product` (for sale, batteries, power: three kinds of rounds and more).
- `stackup`: `JLC04161H-3313` (default for 4 layers), `JLC04161H-7628`, `2L-1.6` (default for 2 layers), `2L-1.0`, `2L-0.8`.

`rules`, mm. Only what differs from the default needs to be written. `setup.json` may carry the same block; `epcb.py setup` writes it into EasyEDA **and** into `pcb.json`.

| Key | Default | Meaning |
|---|---|---|
| `track_track` | 0.10 (2 layers 0.15) | track to track |
| `clearance` | 0.15 | everything else between two nets |
| `edge`, `cut` | 0.30 | copper to board edge, to a cut-out |
| `pour_edge`, `pour_clearance` | 0.50, 0.254 | ground pour to the edge, to other nets |
| `hole_hole` | 0.25 | wall to wall |
| `pair_skew` | 0.15 | largest length difference of a pair |
| `neck` | 0.12 | copper narrower than this counts as a neck |
| `via` | `{"sig": [0.20, 0.45], "pwr": [0.30, 0.60]}` (2 layers 0.30/0.60, 0.40/0.80) | hole, pad |
| `fab_via` | `{"min_hole": 0.20, "min_pad": 0.45}` (2 layers 0.30, 0.50) | smaller costs extra |
| `plane_net` | `GND` | net of the planes |
| `net_rules` | `[]` | `[{"match": "^USB", "track": 0.3, "other": 0.2}]`, filled in by `setup` from the classes |

## setup.json
See `templates/setup.json`. Shapes: `"rect": [x0, y0, x1, y1]` with `"r"` for round corners, `"circle": [x, y, r]`, or `"points": [[x, y], …]`. Holes: `[name, x, y, hole, pad, net]`; pad equal to the hole means not plated. Keep-outs: `"no"` takes `part`, `track`, `fill`, `pour`. Classes: `width` and pair values are `[smallest, usual, largest]`; `via`, `track_gap`, `other_gap`, `edge_gap` are optional. Running `setup` again replaces only what an earlier run made. It stops when somebody else drew the outline.

## Environment
`PYTHONUTF8=1`. `PYTHONPATH` may point to a folder with extra packages (for example `pyamg`) when nothing can be installed. `EPCB_CAD_PYTHON` names the Python of the CAD environment for `fit3d.py`.
