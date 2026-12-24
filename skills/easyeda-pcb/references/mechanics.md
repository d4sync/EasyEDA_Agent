# Does it fit?

Two boards were laid out twice because a part stood where the other thing was high. Check this at the placement stage, not at the end.

1. Get models: `epcb.py step` exports this board. For the other thing take the maker's STEP file or one from the owner. Do not put other people's models into a public repository.
   No model of the battery, display or case? Describe them with `"boxes"` in `fit.json`: size and height from the drawing in the datasheet, plus the tolerance the maker allows. A box model finds the same collisions.
2. `fit3d.py look model.step` lists the biggest bodies with their boxes. Find the board or the reference plane, one screw hole and the direction of the axes.
3. Fill in `fit.json` (template): which axis points where, one common point (best: the centre of the same screw hole), and the gap between the two boards. Verify the alignment with a second feature, for example another hole or the plug. A mirrored model looks right at first sight.
4. `fit3d.py` prints the smallest clearance of every part and draws two pictures. `fit_parts.png` shows the other thing from above as a relief with all parts of this board at the places where they will sit: the best picture to talk about with the owner, who can point at a free area (`"turn"` rotates it like their photo, `"labels"` names places, `fit3d.py map` redraws it in seconds). `fit_map.png` shows the height that is left everywhere: red hits, orange too close, yellow under 3 mm. `fit3d.py pic` makes views of both together and sections. If parts of the other thing come from different models (board and cooler), give each file its own axes in `"other"`.
5. Move the parts, not the numbers: low parts over high places, tall parts over free places. The yellow and green areas of the map show where a cluster can go.

Clearance: 0.5 mm for parts that never move, 1 mm beside metal, 2 mm and more for a fan or a cooler that gets hot, 0 mm only where the owner wants boards to rest on each other, and then only ground copper under mask at that place.

The model does not show: plugs and cables with their bending radius, flex cables (bend radius at least ten times the thickness), solder joints and pin ends on the other side (up to 1.5 mm), swollen batteries (leave 10 % of the thickness), fingers, screwdrivers, tolerance of the case. Think each of them through.

Parts without a 3D model are missing in the STEP file, so list them (compare the part count with the solids of `look`) and give them a height by hand.

Needs a second Python environment because the CAD library is large, see `fit3d.py -h`.
