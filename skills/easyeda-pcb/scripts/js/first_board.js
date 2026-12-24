// only when EasyEDA did not make them by itself: one schematic, one PCB and the board that joins them
const s = await eda.dmt_Schematic.createSchematic(), p = await eda.dmt_Pcb.createPcb(); return {schematic: s, pcb: p, board: await eda.dmt_Board.createBoard(s, p)};
