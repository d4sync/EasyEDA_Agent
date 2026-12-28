# Placement and routing by hand

## Placement
`placement.md` comes first: route plan, trial, eyes and numbers. Here is only the short order.
Write `placement.json`: `[["U1", 18.5, 12, 0, "top"], …]`, then `epcb.py place placement.json`, `epcb.py dump`, `rt.py img`. Open `build/3d/fit_room.png` first: it shows how tall a part may be at each place, below the case and over the thing the board is mounted on (`mechanics.md`). Think in this order:
1. Things that cannot move: connectors, holes, buttons, displays, antennas with their free area at the board edge. Then the tall parts (coils, electrolytics, plugs, headers) into the zones that have the height.
2. The path of the power from the connector to the load, as short and straight as possible, without crossing signals.
3. Each switching regulator as one tight group. The input capacitor touches the chip's input and ground pins, the coil sits at the switch pin, the feedback parts at the feedback pin, away from the coil.
4. Crystal beside its pins, away from edges, cables and switch nodes.
5. ESD parts directly at the connector, on the way in.
6. Quiet things (audio, sensors, references) far from regulators and fast buses.
7. Decoupling at every supply pin, on the same side as the chip, ground end with its own via.
8. Turn parts so that their tracks do not cross. Ten minutes of turning saves hours of routing.
9. Space for a hand and an iron: rows of small parts at least 0.3 mm between pads of neighbours, more beside tall parts.

Then ask of every group: what would I be ashamed of in a review? `rt.py parts` lists sizes and overlapping outlines, `rt.py check` pads that touch (EasyEDA's DRC stays silent when they carry the same net), `rt.py img` shows pins and nets while you plan the turns, `epcb.py shot3d` the bodies. All of them work before anything is routed.

## Writing copper
`routes/<block>.py`, listed in `routes/ORDER`:

```python
from rt import Block, P
def build():
    b = Block()
    b.T('SDA', 'L1', 0.15, [P('U1', 5), (12.0, 30.2), P('R3', 1)])       # corners become 45 degrees by themselves
    b.V('SDA', 14.0, 31.0)                                              # signal via; 'pwr' for the larger one
    b.vgrid('VSYS', 20, 40, 3, 4, 0.9)                                    # via array
    b.F('VSYS', 'L1', [(18, 38), (24, 38), (24, 45), (18, 45)])            # solid area, does not avoid other nets
    b.Pour('GND', 'L2', [(0, 0), (40, 0), (40, 30), (0, 30)], prio=1)      # avoids other nets
    b.Mask('L4', [(28, 25), (34, 25), (34, 27), (28, 27)])              # opening in the solder mask over copper of one net: shielding tape, gasket, more solder on a high-current area
    b.TP('SDA', 30, 12)                                                 # test pad; on the bottom unless you name the layer: b.TP('SDA', 30, 12, 1.0, 'L1')
    return b
```

Comment why, not what. `rt.py check` finds spacing, edge, hole and connection faults before anything touches the board and lists pair lengths. `epcb.py plan` shows what a push would change, `epcb.py push` applies the difference, reloads, compares and runs the DRC. It deletes only copper that an earlier push made; copper drawn by the owner is reported and kept.

Order: power loops → pairs → fast buses → clocks → audio, sensors → slow signals → ground vias at every ground pad → planes → `rt.py stitch` proposals, reviewed one by one.

### Bundles of parallel lanes
Work out the numbers once, before writing twenty tracks (spacing 0.15, track 0.15, small via 0.45):

- Lane pitch 0.30. Where the bundle turns by 45 degrees, move each lane's corner by pitch x tan(22.5) = 0.124 mm along the lane, not by a full pitch. Shifted by a full pitch the diagonals end up 0.06 mm apart, and every lane of the bundle reports a fault.
- Test for a diagonal: x+y (or x-y) of neighbouring lanes differs by at least 0.424. Leave 0.44: a value on the limit fails by rounding.
- A via needs 0.45 to the centre of the next lane, 0.60 to another via, and x+y at least 0.636 away from a diagonal. Vias at the pads of a fine-pitch chip: two or three staggered rows.
- **Order the pins, not the lanes.** Before a bundle may cross itself, look whether the controller's pins can be swapped so that the order at both ends is the same. Check the pin functions (which I2C, PWM or UART block sits on which pin), then change the schematic source in the same hour.
- A long reset line gets its capacitor at the chip, not at the button.
- Pull-ups belong on the way of the line, at the end where its supply already is. Ask of each one whether the chip has its own (an expander usually has none, a controller has).
- After a part is removed, look for the copper stub that led to it: nothing touches it, so no check reports it.

## The layout walk
When all blocks are on the board, walk from part to part: `layout.py shots`, then open `build/layout/<part>.png` one after the other (top copper, bottom copper seen from the front, photo of the same place) beside the line that `layout.py` measured. Ask at each stop:

| Look at | Good | Bad, and seen on real boards |
|---|---|---|
| Position | order plug → protection → capacitor → chip; hot, noisy and quiet parts apart; room for plug, screwdriver and hand | protection behind the chip, crystal beside the coil, a tall part above the fan |
| Loop | input capacitor touches the supply and ground pin, 1 to 2 mm | capacitor on the other side of the board, ground end far away from the chip's ground |
| Width and vias | area up to the pad, as many vias as the current needs plus one | a 3 A input through two vias; a neck where the area meets the pad |
| Power area | whole | foreign vias in the middle of it, when they could stand 2 mm further |
| Return path | whole ground below, a ground via beside every layer change | pair over a slot, over the gap of a pour, over another supply |
| ESD | plug → clamp → chip in one line, own ground via at the clamp | clamp on a branch, ground through a long track |
| Heat | copper spreads on both sides and in the planes, battery, crystal and display away from it | hot chip on an island of copper, sensor beside it |
| Craft | 45 degrees, even gaps, short and straight | detours, slivers, tracks that squeeze between pads although there is room |

Repair what you would not defend in front of a layout veteran, then write the verdict: `layout.py judge file.json`. It is bound to the copper within 3 mm: a later change there asks for a new look at that part only. A judgement that only repeats the numbers is not one.

## What good copper looks like
- **Return path.** Every fast track has unbroken ground right below it. Where it changes layers a ground via stands beside it, within 1.5 mm. Nothing fast crosses a slot or a gap.
- **Pairs.** Both lines together, same layer, same vias, at most 0.15 mm difference. The bump that corrects the length sits where the difference arises. Join the doubled USB-C pads right at the connector. The length that `rt.py check` prints is all copper of the net, the short link between doubled USB-C pads included, so it is longer than the path of the signal.
- **Clocks and switch nodes.** Three widths away from everything else. Switch node: short and wide, no larger than the current needs, because its area radiates.
- **Power.** Areas, not tracks. Current spreads from a pad in a fan, so the area must be wide right at the pad. Several vias where power changes layers, placed across the current, not in a line behind each other. Start at the real connector pin: a wide area behind a single via is a single via.
- **Do not punch power areas.** A signal or ground via in the middle of a supply area makes the current squeeze around it. Move the via to the other side of the capacitor.
- **Heat.** Copper on both outer layers around the hot part, many vias, no thermal spokes on pads that carry heat or amperes. Vias in a large exposed pad: 0.30 mm holes are fine. No open via in a small pad: it sucks the solder away.
- **Ground pour** in one piece. No slivers, no islands without a via, no long finger that ends in nothing.
- **Fan-outs** regular, tracks parallel with equal spacing, no track between two pads of a small part unless it must be.
- **Joints.** No two outlets of one net leave a pad, via or joint at less than 90 degrees to each other. A track leaves a pad through the middle of an edge or through a corner, never grazing along it. A layer change stands right beside the pad if there is room.
- **Edges.** Copper at least 0.30 mm from the edge, planes 0.50 mm, ground vias along the edge every few mm. No powered copper under screw heads.
- **Antenna.** Free area on all layers exactly as in the module's datasheet, at the board edge, no metal nearby.

## Looking
`rt.py img` is the plan with net names. `epcb.py shot L1 x0 y0 x1 y1` is the truth: EasyEDA's own canvas with a mm scale, 40 px per mm, sharp below about 30 × 20 mm. `epcb.py shot3d` shows bodies and silkscreen. Open the pictures; a file you did not open was not checked.

For each area on each layer ask:
1. Can I follow the current from source to load and back with my finger? Where is the narrowest point?
2. Where does the return current of this fast track flow? Is there a cut in its way?
3. Which via, track or gap would I move if I had to be proud of this?
4. Is there a place where a hand solderer would curse?
5. Does it look calm? Disorder usually marks a real problem.

Bottom-side pictures are seen through the board, so text is mirrored and left stays left.

## When it does not fit
In this order: turn or move the parts of the block, move the neighbouring block, change the pin assignment of the controller (firmware is easier to change than copper), use the other outer layer, make room by moving a connector or slot (ask, it is mechanical). Not on the list: thinner spacing than the rules, tracks on the ground planes, smaller vias that cost extra, a changed footprint.
