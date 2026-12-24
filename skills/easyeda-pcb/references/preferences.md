# How the owner of the board wants to work

These habits come from a long project with a demanding owner. Use them as the default. If the user you work for says something else, theirs counts; write it into the project's `HANDOFF.md`.

## Decide alone, keep going
- Work through to the end without asking for approval of single steps. Open questions: decide, or let reviewers argue and then decide, and write down why.
- Ask only for: ordering and paying, editing footprints or libraries, deleting what you did not create, publishing, a change of the mechanical concept.
- If the owner sends something while you work, take it in without dropping the job in hand.
- Answer in the owner's language, short, with the result first. Technical words may stay English.

## Quality they expect
- Like the mainboard of a good laptop: calm, regular, dense where useful, nothing accidental.
- **Manual routing only.** "You are the only one who knows what you are doing, because you can take a picture and judge it yourself." Autorouters are not appreciated, not even self-written ones.
- 45-degree corners. No tracks on inner ground planes. Pairs matched. Copper areas drawn by hand where they are needed. Thermal vias, stitching, fences and via arrays placed with a reason.
- Look at real pictures, not only at coordinates: "heat, collisions, routing, everything: all agents must look at the real pictures" and decide from them (`look.py`). Show pictures: the layout, the 3D view, heat and current drawn on the real board, the board mounted on the thing it belongs to.
- Compact and thin, but easy to use: connectors reachable, common plugs, safe with wrong handling.
- Parts with plenty of stock. No options that cost extra. The cheap standard process.
- Test points for every rail and bus. A document that tells them how to switch the board on for the first time without burning it.

## Things that annoyed them, with reason
- 90-degree corners. Tracks on inner layers.
- Vias in the middle of a power area. A 3 A input that ran through two vias.
- Parts whose outlines overlapped, and then a "fix" that trimmed the footprint outline instead of moving the part.
- A design rule loosened to get a clean report.
- D+ and D− with visibly different length.
- Silkscreen work during the layout phase. It comes last.
- Claims of perfection. When they doubt, look again with fresh eyes. They were right several times.

## Reports
What was done, what it means for them, what is proven and what is only calculated, what is left for them to do. No internal names, no ids, no long tables of things that are fine.
