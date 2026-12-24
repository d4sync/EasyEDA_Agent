// Board set-up made from setup.json by `epcb.py setup`. args: {del:{poly,line,arc,fill,pad,region:[ids]}, layers, outline:[EasyEDA polygon source], holes, cuts, keepouts, rules, classes, pairs, pair}. mil, y up.
const a = __CLI__.args, P = eda.pcb_MathPolygon, err = [], out = {made: {}}, n = k => { out.made[k] = (out.made[k] || 0) + 1; };
const api = {poly: eda.pcb_PrimitivePolyline, line: eda.pcb_PrimitiveLine, arc: eda.pcb_PrimitiveArc, fill: eda.pcb_PrimitiveFill, pad: eda.pcb_PrimitivePad, region: eda.pcb_PrimitiveRegion};
const go = async (what, f) => { try { const r = await f(); if (r === false || r === undefined || r === null) throw new Error('returned ' + r); n(what); return r; } catch (e) { err.push([what, String(e)]); } };
if (a.layers) { const have = (await eda.pcb_Layer.getAllLayers()).filter(l => l.layerStatus !== 0 && (l.id < 3 || (l.id > 14 && l.id < 47))).length; if (have !== a.layers) await go('layer count', async () => { if (await eda.pcb_Layer.setTheNumberOfCopperLayers(a.layers)) return true; throw new Error(have > a.layers ? 'the board still has copper on its inner layers, delete it there first' : 'EasyEDA refused ' + a.layers + ' layers'); }); }
for (const k of Object.keys(api)) for (const id of (a.del || {})[k] || []) await go('deleted ' + k, async () => (await api[k].delete(id)) !== false);
for (const s of a.outline || []) await go('outline', () => api.poly.create('', 11, P.createPolygon(s), 5, true));
for (const [name, x, y, h, d, net, plated] of a.holes || []) await go('hole', () => api.pad.create(12, name, x, y, 0, ['ELLIPSE', d, d], net || '', ['ROUND', h], 0, 0, 0, plated, undefined, undefined, undefined, undefined, true));
for (const s of a.cuts || []) await go('cut-out', () => api.fill.create(12, P.createPolygon(s), '', 0, 0, true));
for (const [name, layer, s, types] of a.keepouts || []) await go('keep-out', () => api.region.create(layer, P.createPolygon(s), types, name, 5.906, true));
if (a.rules) {
  const R = a.rules; await eda.pcb_Drc.overwriteCurrentRuleConfiguration((await eda.pcb_Drc.getRuleConfiguration(R.preset)).config);      // start from the maker's preset; only the current configuration has the per-layer tables
  const cfg = JSON.parse(JSON.stringify((await eda.pcb_Drc.getCurrentRuleConfiguration()).config)), SS = cfg.Spacing['Safe Spacing'], base = SS[Object.keys(SS).find(k => SS[k].isSetDefault)], rows = base.row;
  const cell = (t, p, q) => { let i = rows.indexOf(p), j = rows.indexOf(q); if (j > i) [i, j] = [j, i]; return [t[i], j]; }, set = (t, p, q, v) => { const [r, j] = cell(t, p, q); r[j] = v; }, get = (t, p, q) => { const [r, j] = cell(t, p, q); return r[j]; };
  const COPPER = ['SMD Pad', 'TH Pad', 'SMD Test Point', 'TH Test Point', 'Via', 'Fill Region/Teardrop', 'Copper/Plane Zone'], each = (s, f) => { for (const k of Object.keys(s.tables)) f(s.tables[k].content); };
  each(base, t => { set(t, 'Track', 'Track', R.track_track); for (const p of ['Track', ...COPPER]) for (const q of COPPER) set(t, p, q, Math.max(R.clearance, 0)); set(t, 'Copper/Plane Zone', 'Board Outline', R.pour_edge); for (const p of ['Track', 'Via', 'Fill Region/Teardrop']) set(t, p, 'Board Outline', R.edge); });
  const lim = (lo, def, hi) => ({status: 1, data: {'1': {minValue: lo, defaultValue: def, maxValue: hi}}}), T = cfg.Physics.Track, V = cfg.Physics['Via Size'], tk = Object.keys(T).find(k => T[k].isSetDefault), vk = Object.keys(V).find(k => V[k].isSetDefault);
  T[tk].form = lim(R.track_min, R.track, 10);
  const v = V[vk].form; Object.assign(v, {viaInnerdiameterMin: R.via[0], viaInnerdiameterDefault: R.via[0], viaOuterdiameterMin: R.via[1], viaOuterdiameterDefault: R.via[1]});
  if (R.hole_hole) for (const o of Object.values(cfg.Spacing['Other Spacing'])) o.form.hole2Hole = R.hole_hole;
  if (a.pair) { const f = Object.values(cfg.Physics['Differential Pair']).find(x => x.isSetDefault).form; f.strokeWidthTables = lim(...a.pair.width); f.diffPairSpacingTables = {status: 1, data: {'1': {minValue: a.pair.gap[0], defaultValue: a.pair.gap[1], maxValue: a.pair.gap[2] ?? null}}}; f.differentailPairLenTolerMax = a.pair.tolerance; }
  const use = {};
  for (const [name, c] of Object.entries(a.classes || {})) { use[name] = {};
    if (c.width) { T[name] = {editName: name, unit: 'mm', isSetDefault: false, form: lim(...c.width)}; use[name].Track = name; }
    if (c.track_gap || c.other_gap || c.edge_gap) { const e = JSON.parse(JSON.stringify(base)); e.editName = name; e.isSetDefault = false;
      each(e, t => { for (const q of COPPER) set(t, 'Track', q, Math.max(c.other_gap || 0, get(t, 'Track', q))); if (c.track_gap) set(t, 'Track', 'Track', c.track_gap); if (c.edge_gap) set(t, 'Track', 'Board Outline', c.edge_gap); }); SS[name] = e; use[name]['Safe Spacing'] = name; }
    if (c.via) { V[name] = {editName: name, unit: 'mm', isSetDefault: false, form: {...v, viaInnerdiameterMin: c.via[0], viaInnerdiameterDefault: c.via[0], viaOuterdiameterMin: c.via[1], viaOuterdiameterDefault: c.via[1]}}; use[name]['Via Size'] = name; } }
  out.rules = String(await eda.pcb_Drc.overwriteCurrentRuleConfiguration(cfg));
  const back = (await eda.pcb_Drc.getCurrentRuleConfiguration()).config, b2 = Object.values(back.Spacing['Safe Spacing']).find(x => x.isSetDefault); out.readback = {track_track: get(b2.tables[Object.keys(b2.tables)[0]].content, 'Track', 'Track'), track_pad: get(b2.tables[Object.keys(b2.tables)[0]].content, 'Track', 'SMD Pad'), via: Object.values(back.Physics['Via Size']).find(x => x.isSetDefault).form};
  const nets = new Set(await eda.pcb_Net.getAllNetsName()), old = (await eda.pcb_Drc.getAllNetClasses()).map(c => c.name); out.missing = [];
  for (const [name, c] of Object.entries(a.classes || {})) { const L = c.nets.filter(x => nets.has(x)); out.missing.push(...c.nets.filter(x => !nets.has(x))); if (old.includes(name)) await eda.pcb_Drc.deleteNetClass(name); if (L.length) await go('net class', () => eda.pcb_Drc.createNetClass(name, L, null)); }
  const nr = await eda.pcb_Drc.getNetRules(); for (const e of nr) if (e.type === 'netClass' && use[e.name]) { Object.assign(e, use[e.name]); for (const s of e.sub || []) Object.assign(s, use[e.name]); } if (Object.keys(use).length) out.netrules = await eda.pcb_Drc.overwriteNetRules(nr);
  const dp = (await eda.pcb_Drc.getAllDifferentialPairs()).map(d => d.name); for (const [name, p, m] of a.pairs || []) { if (!nets.has(p) || !nets.has(m)) { out.missing.push(p, m); continue; } if (dp.includes(name)) await eda.pcb_Drc.deleteDifferentialPair(name); await go('pair', () => eda.pcb_Drc.createDifferentialPair(name, p, m)); }
}
out.err = err; return out;
