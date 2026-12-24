// test pads (free pads TPn) get no opening in the stencil: solder on them would be printed for nothing. Returns how many were changed.
let n = 0; for (const p of await eda.pcb_PrimitivePad.getAll()) { if (![1, 2].includes(p.getState_Layer()) || !/^TP\d+$/.test(p.getState_PadNumber())) continue; const m = p.getState_SolderMaskAndPasteMaskExpansion() || {}, k = p.getState_Layer() === 1 ? 'topPasteMask' : 'bottomPasteMask';
  if (m[k] < -100) continue; await eda.pcb_PrimitivePad.modify(p.getState_PrimitiveId(), {solderMaskAndPasteMaskExpansion: {topSolderMask: 1.97, bottomSolderMask: 1.97, topPasteMask: -3937, bottomPasteMask: -3937}}); n++; }
return n;
