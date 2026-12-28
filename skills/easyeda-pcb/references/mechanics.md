# Does it fit?

Two boards were laid out twice because a part stood where the other thing was high. The place of the parts is decided by three things together: the circuit, the thing the board is mounted on, and the case. So describe the surroundings **before** the placement.

## Before the placement
1. Write `fit.json` (below) for each side that has a neighbour: the computer module with its cooler, the battery, the display, **the case**. No case yet? Ask for the inner size and height, or agree on one with the owner and write it into the spec; a board without an agreed envelope will be laid out twice.
2. The case as boxes: lid or floor over the whole board with its inner height, each wall with its thickness, ribs, screw posts, the light guide. Leave an opening in the wall box where a plug goes through, and add the plug with its cable outside of it.
3. `fit3d.py room` draws `build/3d/fit_room.png`: the height that is left for a part at every place, in the coordinates of `placement.json`, the wanted clearance already taken off. It needs only the outline. **Open it** and decide in writing: where can the coil, the electrolytic capacitor, the plugs, the pin header stand? Which zone takes only 0402 parts, which only copper? Where do the hand, the plug and the screwdriver come from?
4. `fit3d.py room x0 y0 x1 y1` answers for one place, `rt.py spot W H X Y tall 3.2` lists free places that are also high enough.
5. Then place, and check with the bodies of the real parts (next section). A part that hits is moved together with its whole group, never alone: a regulator without its capacitor beside it is a new fault.

`fit3d.py` also reports parts and board edges that stand less than the wanted clearance **sideways** from something of the same height, such as a wall, a rib or a fan housing.

## The check with real bodies

1. Get models: `epcb.py step` exports this board. For the other thing take the maker's STEP file or one from the owner. Do not put other people's models into a public repository.
   No model of the battery, display or case? Describe them with `"boxes"` in `fit.json`: size and height from the drawing in the datasheet, plus the tolerance the maker allows. A box model finds the same collisions.
2. `fit3d.py look model.step` lists the biggest bodies with their boxes. Find the board or the reference plane, one screw hole and the direction of the axes.
3. Fill in `fit.json` (template): which axis points where, one common point (best: the centre of the same screw hole), and the gap between the two boards. Verify the alignment with a second feature, for example another hole or the plug. A mirrored model looks right at first sight.
4. `fit3d.py` prints the smallest clearance of every part and draws two pictures. `fit_parts.png` shows the other thing from above as a relief with all parts of this board at the places where they will sit: the best picture to talk about with the owner, who can point at a free area (`"turn"` rotates it like their photo, `"labels"` names places, `fit3d.py map` redraws it in seconds). `fit_map.png` shows the height that is left everywhere: red hits, orange too close, yellow under 3 mm. `fit3d.py pic` makes views of both together and sections. If parts of the other thing come from different models (board and cooler), give each file its own axes in `"other"`.
5. **Open `fit_parts.png` and `fit_map.png` yourself and decide from what you see.** The table tells you which part hits. Only the picture tells you where the cluster could go instead. Answer in writing, in the spec or the report:
   - Does the picture make sense at all? The plug of this board lies on the plug of the other one, the screw holes lie on each other, left and right are not exchanged. If not, the alignment in `fit.json` is wrong and every number with it.
   - Which parts stand over high things, and which are high themselves? A clearance of 0.6 mm over a fan is a different thing from 0.6 mm over a chip.
   - Where is a free, low area large enough for the whole cluster, near the connector it belongs to? Mark it with `"labels"` and look again.
   - What is not in the model: cables that leave a connector here, a screwdriver, a finger, air that the fan needs?
   - Then move, run the check again and **open the new picture again**. Keep the picture before and after for the owner.
6. Move the parts, not the numbers: low parts over high places, tall parts over free places. The yellow and green areas of the map show where a cluster can go.

Clearance: 0.5 mm for parts that never move, 1 mm beside metal, 2 mm and more for a fan or a cooler that gets hot, 0 mm only where the owner wants boards to rest on each other, and then only ground copper under mask at that place.

Often forgotten in `fit.json`, each one found by a reviewer on a board that "fitted": the floor and the stand-offs below, the pin ends of plugs on the back, the moulded housing of the USB plug (about 12.4 x 6.5 mm, it reaches below the face of the board, so the opening in the wall must be larger than the socket), the plug on a pin header, screw heads, a cell that swells by 10 %, the soft cell above a metal shell. Copper under a screw head is covered by nothing but solder mask, a metal screw cuts through it: keep-out circle of the head's size on all layers (`dfm.py` finds it), or ground it on purpose with a bare plated ring. Two screws on one line do not hold a board against a plug that is pushed from the other end: a third screw or a ledge.

`fit_parts.png` and `fit_map.png` of a neighbour above the **top** side show the board turned over, left and right exchanged; `fit_room.png` is always the front view.

## What `ignore` hides
`"ignore"` in `fit.json` is only for what touches on purpose. An ignored part is not checked at all, and it is often the tallest one. Add its **plug with cable** as a box under `other`: a 2.54 mm pin header with a plugged housing needs about 16.5 mm above the board, a USB plug about 25 mm in front of the socket. Three reviewers found exactly this gap on our sample board, the scripts did not.

## The screws of the case, before the routing
A hole is cheap before the routing and expensive after it. Plan how the case holds the board as soon as the placement stands, even if the case is designed much later:

1. Collect what every place offers **on both sides**: parts and their height on top, display or keyboard below, cells above, slots, edges. A screw needs all of them free at once; usually only corners and the strip beside a display qualify.
2. Separate the jobs. One group of screws holds the board to one half of the case, so that it stays in place while the case is open; another group closes the case. The posts of a mounted module can do the second job with a longer screw. Screws that only close the case may stand beside a rounded board corner and cost no board area at all.
3. Count the length in a **section drawn to scale**: head, lid, boards, spacer, thread. Look for the wall that is too thin for the insert (a brass insert of 2.5 mm wants 3 mm of plastic) and for the battery above the head.
4. Per hole: clearance hole of the screw (M2 2.4, M2.5 2.9, M3 3.4 mm), not plated unless it should ground the case, 1 mm of board left to the edge, no part and no powered copper under the head **including its play**, ceramic capacitors 5 mm away. Two holes placed symmetrically make the case easier.
5. Between the screws let ribs and the feet of the battery tray press on the board. Reserve these places like parts, with name and radius, so that nobody puts a resistor there later. A long half without support is the usual fault of a handheld: keys push there with 10 N or more.
6. Draw the **way in of every plug and cable** as a box in front of its mouth (mated housing, first bend of the wire, room for the fingers or tweezers) before you choose a hole, a rib or a tray foot, and check screws, ribs and tall parts against these boxes by script. A screw post that is clear of all parts can still stand exactly where the speaker plug goes in; the parts check does not see it. The same boxes tell you that an "empty" strip near a chip is not free for a button. When a screw and a side-entry socket fight for the same corner, look first for the **top-entry version of the same series**: the mating plug stays the same, the area in front of the mouth becomes free, and the screw can go back to the corner. Check in the drawing of the maker the mated height, the side of pin 1 and that nothing (cell, tray, lid) lies above it.
7. `bend.py` compares the variants (`bend.json`: supports, pressed places): deflection and strain at every capacitor, with a picture. One support in the middle of the free area is often worth more than two more at the edge. It is a calculation with rigid supports, so use it to choose, not to promise.

## Parts that break
Ceramic capacitors crack when the board bends: near screws, slots, break-off edges and plugs that are pushed by hand. Keep 5 mm distance, or turn the part so that its long side is parallel to the edge or the bend, use the smaller size, support the board under each plug. A cracked capacitor on a battery or a strong rail is a fire, not only a failure.

The case: flame class V-1 or better around cells and power (ordinary printed plastic is not), vents about 1 mm wide, no metal near nets that are not ground, and the outer surface in the heat simulation.

The model does not show: plugs and cables with their bending radius, flex cables (bend radius at least ten times the thickness), solder joints and pin ends on the other side (up to 1.5 mm), swollen batteries (leave 10 % of the thickness), fingers, screwdrivers, tolerance of the case. Think each of them through.

Parts without a 3D model are missing in the STEP file, so list them (compare the part count with the solids of `look`) and give them a height by hand.

Needs a second Python environment because the CAD library is large: `fit3d.py setup` makes it once for all projects.

## Something on both sides, or parts without a 3D model
One file per side: `fit_front.json`, `fit_back.json`, run `fit3d.py -c fit_back.json`. Parts without a 3D model are listed as "NOT CHECKED"; give them as boxes under `"own"` with the height of their datasheet. Solder joints of plugs on the far side belong there too (0.3 mm).
