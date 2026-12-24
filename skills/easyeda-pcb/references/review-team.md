# A review team that argues

Use it when the owner asks for it, for a board that will be sold, or when power and batteries are involved. It costs many tokens, so ask for the go-ahead unless it was given. On the board this skill comes from, the second round, where reviewers attacked each other, found more real faults than the first.

## Set-up
1. Finish your own checks first. Reviewers shall not spend their time on things a script finds.
2. `review_pack.py r1` makes the folder with net list, Gerbers, audit, simulation and real pictures of every area on every layer. Fill in the marked lines of `BRIEF.md`: what the board is, power path with ratings, fast nets, the rules, what the owner has settled.
3. Three to five reviewers. Each reviews the **whole board** but comes from another trade, for example: laptop mainboard layout, power electronics, EMC laboratory, mixed signal and audio, failure analysis and field returns. For a large board a first round by blocks is useful, but the round over the whole board finds the faults between the blocks.

## Stage A: alone
Start all of them at once, with the same brief and one sentence about their background. They work blind, without seeing each other's files. They only read; you are the only one who touches EasyEDA. They must open the pictures themselves (every area on every layer, heat, current, mechanical fit) and write one line per picture into `w_<name>/looked.md`: what they saw, not only the file name. **Send a report back when that list is missing or generic**: findings from coordinates alone were the worst ones, and faults that a glance would show were overlooked.

## Between the stages: your work
Merge doubles. **Recalculate every number that decides something**, open the picture of every place yourself. Drop what is wrong and say why. Typical errors of reviewers: positions estimated instead of read, a datasheet of a similar part, a limit that belongs to another package, worst cases added up that exclude each other, a fix that is not possible because something is already there.

## Stage B: the fight
Fill in `DEBATE.md`: the findings on the table, competing cures side by side, and for each reviewer a special target, best a claim that hurts their own idea. They answer AGREE, AGREE WITH CHANGE or REJECT, each time with their own evidence. Wake the same reviewers up again if you can, they still know the board.

## Decision
You decide, not the majority. Write `DECISIONS.md`: topic, opinions, decision, reason. One against four can be right when the one has the datasheet page. Then fix, run all checks, look at the pictures, and show the changed places to a reviewer once more.

Stop when a round brings no blocker, no major finding, and the rest is taste. Usually two or three rounds. A reviewer who finds nothing must be allowed to say so.

## Without sub-agents
Do the same alone, in separate passes: write down the findings of one role, start again from the pictures in the next role, and then try to refute each finding as if somebody else had written it.

## Safety
Sub-agents get read access to the review folder and write access only to their own sub-folder. They do not call `easyeda-pro`, install nothing, order nothing, and do not start agents of their own. Their report is an opinion, never the owner's permission.
