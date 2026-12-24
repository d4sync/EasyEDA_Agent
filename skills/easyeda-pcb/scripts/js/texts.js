// free texts on the silkscreen. args {remove: [ids of an earlier call], add: [[text, x, y, height, rot, side], ...]}   mm, y down, x y = centre of the text, side 'top' or 'bottom'
const a = __CLI__.args, K = 0.0254, r = v => Math.round(v * K * 1e3) / 1e3, bad = [], out = []; const live = new Set(await eda.pcb_PrimitiveString.getAllPrimitiveId());
const old = (a.remove || []).filter(i => live.has(i)); if (old.length) await eda.pcb_PrimitiveString.delete(old);
for (const [t, x, y, h, rot, side] of a.add) {
  const b = side === 'bottom', p = await eda.pcb_PrimitiveString.create(b ? 4 : 3, x / K, -y / K, t, 'default', h / K, (h < 0.75 ? 0.127 : 0.15) / K, 5, rot || 0, false, 0, false, false);      // no mirror flag: the bottom layer is turned over by EasyEDA itself
  if (!p) { bad.push(t); continue; } const id = p.getState_PrimitiveId(), q = await eda.pcb_Primitive.getPrimitivesBBox([id]); out.push([id, t, side, q ? [r(q.minX), r(-q.maxY), r(q.maxX), r(-q.minY)] : null]);
}
return { removed: old.length, out, bad };
