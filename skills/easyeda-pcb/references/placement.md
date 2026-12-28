# Placement: half of the layout is decided here

A board with 293 parts was placed from coordinates, checked for collisions, called clean, and refused by its owner at first sight. No collision is not good. A second draft with more air looked better, and the solver showed that its current loops had become larger. So: the way of the current first, then the parts, then eyes **and** numbers.

## Route plan first
Before a part is moved, write down for each block, in this order:
1. **Hot loops.** Buck: input capacitor, chip input, chip ground. Boost: **diode and output capacitor**, not the input. Charger with two bridges: one loop on each side.
2. **Large currents**: where they come in, where they leave, one direction, room for a wide area and the vias. Their way back must not cross below audio, crystals, sensors, feedback.
3. **Fast nets**: which edge of the chip, which layer, which way, how long, where a layer change needs its ground via. Slots and cut-outs go through the ground planes too: nothing fast crosses them or runs along their edge (1.5 mm).
4. **Pairs**: both pins leave on the same side, nothing between the lines, protection in line, series resistors at the driver. Width and gap from `impedance.py` for your stack-up.
5. Corridors between the blocks, with width, layer and the nets in them.

Then place the parts along these ways. A part that forces a detour is in the wrong place or turned the wrong way.

## Copper plan: the low-impedance ways
Tracks alone are not a plan. Every supply net gets an area drawn corner by corner, before the parts are fixed:
- **Table of the areas**: net, layer, worst-case current, narrowest place in mm, vias, where the current comes back.
- Wide right at the pad, straight along the current, no neck, no foreign via in the middle. About 0.35 mm of outer 1 oz copper per ampere is the least with a plane below; plan several times that where there is room.
- Layer change: 1 A per 0.30 mm hole, one spare at **each** end, set across the current. A ground via group at both ends of each large area: the way back needs the same care as the way there.
- Capacitors sit on the area and on a ground via, not behind a thin track.
- Switch nodes short and only as wide as the current needs. Heat pads get area and vias.
- Leave room for the ground pour on the outer layers, so that it stays in one piece.
- Voltage drop of each branch, there **and** back, at the worst current: `return_path.py` with `"f": 0` works on a draft; `flow.py` on the finished copper also gives the current of each via. A 5 V load of 5 A should lose no more than about 50 mV in the copper.
- Measure narrow places with a tool that was tested on shapes with a known answer; a wrong measurement looks just as convincing as a right one.

## A plan has pictures
The owner cannot check coordinates. Export for every plan, into `docs/`: floor plan with all variants, power flow with amperes on the arrows, fast nets with layer, length and vias, **one copper map per layer** coloured by net, each block flat, in 3D and with its hand-drawn copper, the current there and back, before and after side by side, and in a review each finding with a red circle, who raised it, who objected, how it was decided. One sentence per picture: what it shows. Open each picture yourself first: can it be read?

## What lies on top later
A part that is plugged or laid on the board later (M.2 card, battery, display, cable, shield) is an area with a height limit, from the first draft on, and a hard error in the checker:
- **M.2 card**: 22 mm wide, from the socket to the screw. Height below it = seating height of the socket = height of the standoff; both from the makers' drawings, and they must agree (socket H4.2: 2.5 mm). A double-sided card carries parts up to 1.5 mm on its lower face, so only 0402 parts may stay below; bulk capacitors go beside it. Keep 3.5 mm round the screw free. Print the card length next to it.
- **3D models can have the wrong height.** A standoff model was 1.5 mm instead of 2.5 mm and made a wrong clearance look exact. For every part that decides a clearance read the drawing.

## Drafts: work without touching the board
`draft.py` holds a placement and its trial copper in a folder of `drafts/` (`placement.json`, `copper.json`), so that variants and blocks live side by side and nothing happens in EasyEDA. The order of work: `start` → move parts and write copper by hand → **`tiles` and `view3d`, open every picture, write the looking log** → `check` → `loops` → again. It draws the true shape of every pad; openings and pegs travel with their part. `check` names what no picture proves: a via hole inside a pad, copper in the ring of a fiducial, a row of vias that has grown into a slot across the planes, a net in two pieces. For a team: `blocks.json` says which part belongs to whom, `shared.json` holds the copper that several blocks use, `merge` puts the blocks together and names the parts that a block moved although they are not its own. The finished `placement.json` goes to `epcb.py place`.

## Try the plan before it is frozen
`return_path.py` solves the way there and back (PEEC) on exported copper, and on a **draft** that was never in EasyEDA (`return_path.py draft file.json`). Try as often as you like, a loop needs seconds.
- **The trial copper is routed by hand**, point by point from the picture, like copper that goes to the factory: 45 degrees, real widths, no pad touched, ground vias. No autorouter, no path finding of your own, also not "only for the test": joining pads by straight lines tells you how good a placement could be, not whether it can be routed. All nets of the block, the ugly ones first; they decide whether the placement is right. It is slow, and it is the part that makes a board fit for sale. The trial routes become the start of the real ones.
- The solver works on a grid. A neck narrower than a cell gives a voltage drop that jumps by 20 % when the grid moves by a fraction of a millimetre (seen: 25 or 30 mV for the same copper). Direct current therefore runs on the finest grid; when a number is close to its limit, or two tools disagree, solve again with another `quality` before you believe either.
- Compare variants with the same model, not one number with a rule of thumb. "Possible" in the table is the inductance of the way there alone, with an ideal way back.
- Typical gain, seen: the input capacitor of a SOT-23-6 buck stood beside the supply pin, its ground end on the far side from the ground pin. Turned across both pins: 0.85 -> 0.55 nH, loop 22 -> 6.5 mm2.
- A better number can still be a worse board: the same move touched the coil. Check clearance, soldering and the ways of the neighbours again.

## Eyes and numbers
Neither has the last word. Numbers show what a picture hides (a way back that goes round, a loop that grew). Pictures show what numbers hide (crowding beside empty space, crooked rows, a tall part in front of a small one, no room for a plug, a finger, an iron). When they disagree, find out why and write it down.
Look at close-ups of about 20 x 20 mm, flat without ratlines and in 3D, straight and at 45 degrees. A picture of the whole board proves nothing.

**Every round leaves a looking log**, one line per picture that was really opened: `round | picture | what I see, the ugly things too | what I changed because of it`. At least per round: one flat close-up per group of parts, the copper map of each outer layer, one 3D picture straight and one tilted. Questions to answer while looking: does each pin have a straight way out; does a track cross another only because a part sits on the wrong side or is turned the wrong way; is it crowded beside empty space; is there room for the ground vias, the plug, the iron? After the last change open **new** pictures: one taken before the change does not count. Whoever leads the agents checks the log and opens a sample of the pictures personally; "0 errors" without a log is not a finished block.

Holes count as obstacles too: locating pegs of sockets and nuts are holes in the footprint, not pads, so a checker that only knows pads and outline lets a pair run straight through one.

## What a veteran sees at once
- high-frequency capacitor at its pin with a short ground end, bulk capacitor behind it in the direction of the current
- order plug, protection, capacitor, chip; the supply side of a clamp towards the plug
- the feedback network on the quiet side, away from coil and switch pin
- crystal at its pins, capacitors symmetrical. On a 4-pin crystal the two active pins lie on a **diagonal**: try all four rotations on paper. Right is the one where one track enters the near active pad from the side and the other passes along the edge to the far one; if a track has to go round a ground pad and the whole body, turn the part by 90 degrees. Then the capacitors stand outside, each with its own ground via, and no via of another net closer than about 0.5 mm. "It is only a slow crystal" is no reason to accept the detour. No track runs below the body between the pads either, not even its own second line; only a ground via may sit there. The two active pins may be exchanged, a crystal has no polarity. Do not put the ground via into the pad: a pad of 1.4 x 1.2 mm gets about 0.10 mm³ of solder, an open 0.3 mm hole through 1.6 mm holds 0.11 mm³
- 1 to 1.5 mm free in front of the busy side of a fine-pitch chip
- rows in one line and direction, even gaps, equal channels placed equally
- room round the parts the owner has placed: at least 1 mm
- least gaps between bodies and pads: 0402 to 0402 0.35, 0402 to chip 0.4, chip to chip 0.5, to coils, plugs, buttons 0.7 to 0.8, capacitors 1.0 from edge and slots (flexing cracks them)

## Large boards: a team
When the owner asks for it or agrees (it costs tokens), about 100 parts and more:
1. **Planner**: at least two really different floor plans, compared with numbers; route map; zones that do not overlap; one order per block.
2. You judge the plan on its pictures.
3. **One agent per block**, each with its own copy of the placement and its own zone. Each writes the route plan of its block, tries it, looks, repairs, at least four rounds.
4. You merge, look at the borders between the blocks.
5. **Critics** who do not see each other's reports: current loops, copper areas with drop and heat, fast nets and way back, mechanics and assembly, craft. They answer each other, the block's author may defend it, you decide each finding with a reason.
6. Repeat until a round brings nothing important. Then place it on the real board, look again there, and show the owner before and after.

Only you touch EasyEDA. The agents work on files.

What this costs and how it stays in hand:
- **Copper that crosses blocks** (supply trunks, buses) lives in one shared file that the blocks only read. A block that needs it changed writes a proposal; you merge the proposals and give out the new version. Otherwise two blocks move the same copper.
- **One or two agents at a time**, not all at once: seven together can use up a whole usage window and then all stop in the middle. Ask how much of the window the owner wants to keep. Finish the block that is nearest to done first.
- Every agent saves its files after each round, so that an interruption costs one round. After an interruption check the files yourself; a new agent on the saved files is often cheaper than waking one with a long history.
- "All nets drawn" is not "good": after the merge measure necks, vias, voltage drop and loops of the whole board again.
- Heights come from the maker's drawing. The 3D model of a nut or socket can be wrong by a millimetre.
- A generator script must not read a file that it (or the script after it) writes. Inputs are frozen copies; otherwise the second run works on its own result and every repair is applied twice.
- Parts that will be added or removed are entered in the draft at once (a list "to add" that copies the outline of a part of the same package, a list "to remove"), and one script compares the draft's nets with the schematic sources. Do it on the same day, or the draft and the schematic drift apart.
- Two rounds of critics, not one: first by topic (power, fast lines, mechanics, workmanship), then one critic per block who judges that block completely. The coordinator opens every tile of the board as well and writes one line per picture. The second round finds what the first cannot: a via hole inside a pad, copper in the clear zone of a fiducial, a lone part beside a tidy row.
- The brief of a critic says: open the pictures, write what you see, and only then measure. Whoever measures first looks only for what the numbers already said.
- Pictures for looking and pictures for measuring are different things. For looking: bodies shaded by height, real pad shapes, two layers side by side, names on parts and on big copper only, one tile per 15 to 20 mm. Draw L-shaped and other special pads with their true outline. A bounding box shows shorts that do not exist and hides room that does.
- When a picture and a check disagree, stop and find out which one is wrong before you touch the copper or trust either again.
- A critic's coordinates are a proposal. Look at the copper at that spot first: the free place on a placement picture may be full of vias.
- A mated plug and its cable need room as well: draw the plug's body and the first centimetre of cable in front of every connector, and keep parts higher than the plug's lower edge out of it.
