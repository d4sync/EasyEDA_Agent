# How the owner of the board wants to work

These habits come from a long project with a demanding owner. Use them as the default. If the user you work for says something else, theirs counts; write it into the project's `HANDOFF.md`.

## Decide alone, keep going
- Work through to the end without asking for approval of single steps. Open questions: decide, or let reviewers argue and then decide, and write down why.
- Ask only for: ordering and paying, editing footprints or libraries, deleting what you did not create, publishing, a change of the mechanical concept.
- If the owner sends something while you work, take it in without dropping the job in hand.
- Answer in the owner's language, short, with the result first. Technical words may stay English.

## Quality they expect
- **The layout comes first**: copper, EMI, EMC, heat, current, voltage and physical position. "The schematic alone is not enough" was said to an agent that kept checking values and net names. Parts must hit neither the thing the board is mounted on nor the case; the board shall be as thin as it can be. Report about the board that will be held in the hand.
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

## Firmware
Only on request; layout first. If nothing else is said: Arduino IDE with FreeRTOS. The rules that the hardware imposes are written down during the design (`templates/firmware-rules.md`), because later nobody remembers why.

## Deliverables
Always in one folder with a date, never loose files of different days: `auto.py release`. Old folders stay, but are named as old. Pictures for the owner carry a title and the state they show.

## Reports
What was done, what it means for them, what is proven and what is only calculated, what is left for them to do. No internal names, no ids, no long tables of things that are fine.
- Placement gets as much care as routing. Plan the routes first, try them, then place; many rounds are welcome.
- Why they insist on looking: tools that work only with coordinates and numbers make a model do what it has hardly learned, while it has seen very many pictures of boards. Let it use its eyes (`SKILL.md`, "Why this skill makes you look").
- Eyes and numbers together: no preference for one, use what fits the question and explain a contradiction.
- Keep pictures of the current's way there and back in the documents, so that the owner can check them later.
- Trial routing by hand, copper areas included; slow and thorough is wanted, a product for sale is worth it.
- Every plan is exported as pictures, not only as text.
- Pictures for the owner without ratlines.
