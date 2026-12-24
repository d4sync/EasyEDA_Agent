// Changes placed parts of the schematic where they stand. args.list: [[page, ref, 'C123' | 'yes' | 'no']]. A new part number is taken only when the library gives both parts
// the same footprint, and every pin must keep its number and place, so wires, nets and copper stay valid. yes / no: in the parts list or not fitted.
// uses eda.sch_SourcePrimitiveComponent.replace, eda.sch_SourcePrimitiveComponent.update, eda.sch_SourcePrimitiveComponent.get (named here for `epcb.py compat`)
const A = __CLI__.args, X = eda.sch_SourcePrimitiveComponent, out = [], isC = v => /^C\d+$/.test(v);
const fixed = new Set(['Symbol', 'SymbolName', 'Device', 'DeviceName', 'Devices', 'Footprint', 'FootprintName', 'Footprints', 'Unique ID', 'Designator']);      // kept by EasyEDA itself
const at = r => ({ projectId: A.project, schematicName: A.schematic, pageName: r[0] }), pinsOf = async (c, id) => ((await eda.sch_SourcePin.getGeometry({ ...c, primitiveId: id })).value || []).map(p => [p.pinNumber, p.x, p.y].join()).sort().join(' ');
const now = {}; for (const r of A.list) { const g = await X.get({ ...at(r), designator: r[1] }); if (g.ok && g.value) now[r[1]] = g.value; }
const codes = [...new Set([...A.list.map(r => r[2]), ...Object.values(now).map(v => v.properties['Supplier Part'])].filter(v => v && isC(v)))], dev = {};
for (let i = 0; i < codes.length; i += 40) for (const d of await eda.lib_Device.getByLcscIds(codes.slice(i, i + 40)) || []) dev[(d.otherProperty || {})['Supplier Part']] = d;
for (const r of A.list) {
  const [page, ref, v] = r, c = at(r), g = now[ref]; if (!g) { out.push([ref, 'not found on page ' + page]); continue; }
  const id = g.primitiveId, old = g.properties, was = await pinsOf(c, id); let q;
  if (isC(v)) {
    const d = dev[v], o = dev[old['Supplier Part']]; if (old['Supplier Part'] === v) { out.push([ref, 'ok', 'was ' + v + ' already']); continue; }
    if (!d) { out.push([ref, 'no part ' + v + ' in the library']); continue; }
    if (!o || !d.footprintUuid || o.footprintUuid !== d.footprintUuid) { out.push([ref, 'another footprint than ' + old['Supplier Part'] + ', not possible in place']); continue; }
    q = await X.replace({ ...c, primitiveId: id, libraryUuid: d.libraryUuid, name: d.name });
  } else { const pr = {}; for (const [k, w] of Object.entries(old)) if (!fixed.has(k)) pr[k] = w; pr['Add into BOM'] = v; q = await X.update({ ...c, primitiveId: id, properties: pr }); }
  if (!q.ok) { out.push([ref, 'refused: ' + ((q.error || {}).message || JSON.stringify(q.error))]); continue; }
  const h = (await X.get({ ...c, designator: ref })).value; if (!h) { out.push([ref, 'LOST after the change, build the page again']); continue; }
  const p = h.properties, err = []; if (await pinsOf(c, h.primitiveId) !== was) err.push('PINS MOVED'); if (p['Unique ID'] !== old['Unique ID']) err.push('new unique ID');
  if (isC(v) ? p['Supplier Part'] !== v : p['Add into BOM'] !== v) err.push('the property did not change');
  if (h.primitiveId !== id) err.push('new id ' + h.primitiveId);
  out.push([ref, err.length ? err.join(', ') + ': build the page again' : 'ok', isC(v) ? old['Supplier Part'] + ' -> ' + v + ', ' + (old.Value || '') + ' -> ' + (p.Value || '') : v === 'no' ? 'not fitted' : 'fitted']);
}
await eda.sch_SourceDocument.waitForPersistReady({ projectId: A.project, timeoutMs: 60000 }); return out;
