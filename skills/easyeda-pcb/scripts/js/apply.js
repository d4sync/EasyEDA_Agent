// Everything but tracks and pours in one command group (since EasyEDA 4.1.93): one step for the owner's undo, and rolled back as a whole if the snippet breaks off.
// args: {del:{line,via,fill,pour,pad:[ids]}, add:{line,via,fill,pour,pad}} in mm, front view. Written by epcb.py push.
const a = __CLI__.args, M = 1 / 0.0254, P = eda.pcb_MathPolygon, err = [], n = {del: 0, add: 0};
const api = {line: eda.pcb_PrimitiveLine, via: eda.pcb_PrimitiveVia, fill: eda.pcb_PrimitiveFill, mask: eda.pcb_PrimitiveFill, pour: eda.pcb_PrimitivePour, pad: eda.pcb_PrimitivePad};
const pg = q => { const o = [q[0][0] * M, -q[0][1] * M, 'L']; for (const p of q.slice(1)) o.push(p[0] * M, -p[1] * M); o.push(q[0][0] * M, -q[0][1] * M); return P.createPolygon(o); };
const D = eda.pcb_Document, g = D.beginCommandGroup ? await D.beginCommandGroup('epcb.py push').catch(() => null) : null;
try {
for (const k of Object.keys(api)) for (const id of a.del[k] || []) { try { if (await api[k].delete(id) === false) throw new Error('refused'); n.del++; } catch (e) { err.push(['delete ' + k, id, String(e)]); } }
const used = new Set(); if ((a.add.pad || []).length) for (const p of await api.pad.getAll()) used.add(p.getState_PadNumber());
const free = () => { let i = 1; while (used.has('TP' + i)) i++; used.add('TP' + i); return 'TP' + i; };
const mk = {
  mask: ([L, q]) => api.fill.create(L, pg(q), '', 0, 0, false),      // opening in the solder mask, layer 5 top, 6 bottom
  fill: ([net, L, q]) => api.fill.create(L, pg(q), net, 0, 0, false),
  line: ([net, L, x1, y1, x2, y2, w]) => api.line.create(net, L, x1 * M, -y1 * M, x2 * M, -y2 * M, w * M, false),
  via: ([net, x, y, h, d]) => api.via.create(net, x * M, -y * M, h * M, d * M),
  pad: ([net, L, x, y, d]) => api.pad.create(L, free(), x * M, -y * M, 0, ['ELLIPSE', d * M, d * M], net, null),
  pour: ([net, L, q, prio, name, clr]) => api.pour.create(net, L, pg(q), 'solid', false, name, prio, clr * M, false)};
const put = async (...K) => { for (const k of K) for (const r of a.add[k] || []) { try { if (!await mk[k](r)) throw new Error('nothing created'); n.add++; } catch (e) { err.push(['add ' + k, r, String(e)]); } } };
await put('fill', 'via', 'pad', 'mask');
if (g) await D.commitCommandGroup(g.groupId);
} catch (e) { if (g) await D.rollbackCommandGroup(g.groupId); throw new Error('push broke off' + (g ? ', everything was taken back: ' : ', the board may be half changed: ') + e); }
await put('line', 'pour');      // outside the group: EasyEDA 4.1.140 cuts a new track where another one branches off, and inside a group the pieces are gone afterwards, without any error
if (a.rebuild) { try { await api.pour.rebuildAllCopperRegions(); } catch (e) { err.push(['rebuild', '', String(e)]); } }
return {n, nerr: err.length, err: err.slice(0, 12)};
