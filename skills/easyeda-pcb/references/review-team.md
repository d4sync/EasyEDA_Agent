# A review team that argues, over several rounds

Use it when the owner asks for it, for a board that will be sold, or when power and batteries are involved. It costs many tokens, so ask for the go-ahead unless it was given. On the board this skill comes from, six rounds were held after the first "finished". Rounds in which reviewers attacked each other found more real faults than rounds in which they only reported, and each new **kind** of round found faults the earlier kinds could not see.

`review.py` organises it. `review.py` without an argument always says what comes next.

## The rounds

| Kind | Who | What only this kind finds (real examples) |
|---|---|---|
| `blocks` | one veteran per block, plus a rival | details: a capacitor at the wrong pin, a loop, a sense track. Large boards first |
| `whole` | power, EMC, laptop layout, mechanics and case, failure analysis (more: mixed signal), everybody the whole board | faults **between** the blocks: a return current across the audio, a crystal beside a coil |
| `attack` | one hard question each: every single fault, worst-case tolerance, every pin against the sheet, rules for the sale | a cracked capacitor across a battery, a protection that locks out an empty cell for ever, a charging window that only the firmware kept |
| `blind` | people who are not told what was decided before: power, signals, and one who must build it from the documents alone | what everybody has got used to: a test step that destroys the part, a label beside the wrong resistor |
| `final` | only the changes, and the files for the order. Held last, after silkscreen and documents | side effects of the repairs, documents that are out of date, a part without stock |

`"review": "small"` in `pcb.json` asks for `whole`, `"product"` for `whole`, `attack` and `blind`. After a round with an accepted BLOCKER or MAJOR, or after any change of the board, `final` follows. When only a few vias or a text have moved, `review.py start final delta` with one reviewer is enough; if you take that role yourself, say so in the report. **The end** is reached when a round brings nothing important and the board has not changed since. Then stop: more rounds only produce taste.

## The subject of a review
The physical board. Left alone, reviewers read the net list, because that is easy to quote: in one trial round 14 of 14 findings were about parts and ratings, none about a track. With the rule below, the next round on the same board brought 9 of 9 about copper, position, clearance and heat, with exact new coordinates, and in the fight three reviewers independently found ground copper under a screw head that none of them had seen alone. That is why each report needs a **layout walk**: at least eight places of the board (fewer on a tiny one), each with a verdict on copper, return path and EMC, current and heat, and position, given on its close-up. `review.py fight` counts them and sends the report back when they are missing. The schematic gets a fifth of a report at most, except from those whose question it is (`pins`, `tolerance`).

## One round

1. **Prepare.** Finish your own checks first (`auto.py go` up to this step). Reviewers shall not spend their time on things a script finds. `review.py start whole` makes the folder with net list, Gerbers, audit, simulation, documents and real pictures of every area on every layer, a brief, and one `task_<reviewer>.md` each. Fill in the lines marked `<< >>` in `BRIEF.md`: what the board is, power path with ratings, fast nets, rules, what the owner has settled. From the second round on they are taken over from the last brief; read them again.
   Other areas: `--areas charger 10 5 40 30 usb 0 30 25 50`. Other people: `review.py start whole power emclab laptop mixed failure`, or your own in `reviewers.json` (same form as `templates/reviewers.json`).
2. **Alone.** Start all reviewers at the same time, one agent each, with the prompt: *"Read <folder>/task_<reviewer>.md and do exactly what it says."* They do not see each other's reports. They only read, you are the only one who touches EasyEDA.
3. **Look at the lookers.** `review.py fight` refuses a report when the reviewer has not opened the pictures, wrote empty phrases about them, or left out the layout walk. Send it back. Findings from coordinates alone were the worst ones, and faults that a glance would show were overlooked.
4. **Between.** Note which findings are doubles (in step 6 they get the decision `SAME <ID>`). **Recalculate every number that decides something**, open the picture of every place yourself. Typical errors of reviewers: positions estimated instead of read, a datasheet of a similar part, a limit that belongs to another package, worst cases added up that exclude each other, a fix that is not possible because something is already there.
5. **The fight.** Wake the same reviewers up again if you can, they still know the board: *"Read <folder>/fight_<reviewer>.md and do exactly what it says."* Each one votes on every finding of the others with their own evidence, gets the hardest ones as a special target, and tries to break two things that were called good.
6. **Decide.** `review.py decide` writes `DECISIONS.md` with all findings and votes. You decide, not the majority: one against four can be right when the one has the datasheet page. ACCEPTED, REJECTED, LATER or OWNER, each with a reason; a double gets `SAME POWER-1` and nothing else.
7. **Repair.** Every repair is a new layout: a moved track can cut a ground area off from its only via, a turned part can turn a polarity mark. `auto.py begin "round r2"`, change, `auto.py go`, `auto.py diff`, look at the pictures of the changed places. Write into the last column what was changed and how it was checked.
8. **Close.** `review.py close` refuses while a finding has no decision, adds the round to `docs/review.md`, and says whether another round is needed.

## Rules for the reviewers' agents
They get read access to the review folder and write access only to their own sub-folder. They do not call `easyeda-pro`, install nothing, order nothing, and do not start agents of their own. Three to five at a time are enough; on a small computer they run their programs one after the other. Their report is an opinion, never the owner's permission. A reviewer who finds nothing must be allowed to say so.

## Without sub-agents
Do the same alone with the same files, one role after the other: write the report of one role, start again from the pictures in the next role, then answer each `fight_` file as if somebody else had written the findings.
