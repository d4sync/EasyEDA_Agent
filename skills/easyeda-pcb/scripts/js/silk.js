// designator text positions: {mode:'dump'} or {mode:'restore', d}. Only puts saved positions back, never lays silk out.
const a = __CLI__.args, cs = {}, o = {}; let n = 0; for (const c of await eda.pcb_PrimitiveComponent.getAll()) cs[c.getState_PrimitiveId()] = c.getState_Designator();
for (const t of await eda.pcb_PrimitiveAttribute.getAll()) { if (t.getState_Key() !== 'Designator') continue; const d = cs[t.getState_ParentPrimitiveId()]; if (!d) continue;
  const v = [t.getState_X(), t.getState_Y(), t.getState_Rotation(), t.getState_FontSize(), t.getState_LineWidth(), t.getState_AlignMode(), t.getState_ValueVisible()];
  if (a.mode === 'dump') { o[d] = v; continue; } const w = a.d[d]; if (!w || w.every((q, i) => typeof q === 'number' ? Math.abs(q - v[i]) < 0.6 : q === v[i])) continue;
  await eda.pcb_PrimitiveAttribute.modify(t.getState_PrimitiveId(), {x: w[0], y: w[1], rotation: w[2], fontSize: w[3], lineWidth: w[4], alignMode: w[5], valueVisible: w[6]}); n++; }
return a.mode === 'dump' ? o : n;
