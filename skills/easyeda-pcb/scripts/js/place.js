// args.place: [[ref, x_mm, y_mm, rotation, side 'top'|'bottom', lock?]] : component origin, front view
const M = 1 / 0.0254, by = {}, out = {done: 0, missing: []}; for (const c of await eda.pcb_PrimitiveComponent.getAll()) by[c.getState_Designator()] = c.getState_PrimitiveId();
for (const [d, x, y, r, side, lock] of __CLI__.args.place) { if (!by[d]) { out.missing.push(d); continue; }
  await eda.pcb_PrimitiveComponent.modify(by[d], {x: x * M, y: -y * M, rotation: r, layer: side === 'bottom' ? 2 : 1, primitiveLock: !!lock}); out.done++; }
return out;
