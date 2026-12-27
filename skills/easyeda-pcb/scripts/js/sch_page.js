// Builds one schematic page from data (see sch_build.py). args: {project, schematic, P:{page, parts, texts}, power:[nets], ground:[nets], old:{ids of the previous build}}
const A = __CLI__.args, P = A.P, ctx = { projectId: A.project, schematicName: A.schematic, pageName: P.page }, sleep = ms => new Promise(r => setTimeout(r, ms));
const sch = (await eda.dmt_Schematic.getAllSchematicsInfo()).find(s => s.name === A.schematic); if (!sch) throw new Error('no schematic ' + A.schematic);
const list = async () => (await eda.dmt_Schematic.getAllSchematicPagesInfo()).filter(p => p.parentSchematicUuid === sch.uuid);
let pg = await list();
if (A.fresh && pg.length === 1 && pg[0].name === 'P1') { await eda.dmt_Schematic.modifySchematicPageName(pg[0].uuid, P.page); await sleep(1500); await eda.dmt_Project.waitForReady(A.project, 30000); pg = await list(); }      // use the empty first page of a new project
if (!pg.find(p => p.name === P.page)) {
  const had = new Set(pg.map(p => p.uuid)); await eda.dmt_Schematic.createSchematicPage(sch.uuid); await sleep(1500); await eda.dmt_Project.waitForReady(A.project, 30000);
  const nu = (await list()).find(p => !had.has(p.uuid)); if (!nu) throw new Error('page not created'); await eda.dmt_Schematic.modifySchematicPageName(nu.uuid, P.page); await sleep(1500); await eda.dmt_Project.waitForReady(A.project, 30000);
}
const bad = [], rm = async (api, k) => { for (const id of (A.old || {})[k] || []) { const r = await api({ ...ctx, primitiveId: id }); if (!r.ok) bad.push(id); } };
await rm(q => eda.sch_SourcePrimitiveWire.remove(q), 'wires'); await rm(q => eda.sch_SourcePrimitiveComponent.removeNetFlag(q), 'flags'); await rm(q => eda.sch_SourcePrimitiveText.remove(q), 'texts'); await rm(q => eda.sch_SourcePrimitiveComponent.remove(q), 'comps');
const POWER = new Set(A.power), pinNets = {};
const GROUND = new Set(A.ground);
const created = { comps: [], wires: [], flags: [], texts: [] };
const errs = [], seg = [];      // seg: every stub, to find two nets that touch because parts stand too close
const norm = s => String(s).toUpperCase().replace(/[–—−]/g, '-').replace(/\s/g, '');

// resolve parts
const lcscIds = [...new Set(P.parts.filter(p => p.lcsc).map(p => p.lcsc))];
const devMap = {};
for (let i = 0; i < lcscIds.length; i += 40) {
  const devs = await eda.lib_Device.getByLcscIds(lcscIds.slice(i, i + 40));
  for (const d of (devs || [])) devMap[(d.otherProperty || {})['Supplier Part']] = d;
}
for (const c of lcscIds) for (let n = 0; n < 3 && !devMap[c]; n++) for (const d of (await eda.lib_Device.getByLcscIds([c])) || []) devMap[(d.otherProperty || {})['Supplier Part']] = d;      // a long list sometimes comes back with one part missing: ask for that one again
for (const p of P.parts.filter(p => p.q)) {
  if (devMap['q:' + p.q]) continue;
  const r = await eda.lib_Device.search(p.q, undefined, undefined, undefined, 5, 1);
  const hit = (r || []).find(i => i.name === p.q) || (r || [])[0];
  if (hit) devMap['q:' + p.q] = hit;
}

for (const p of P.parts) {
  const d = p.lcsc ? devMap[p.lcsc] : devMap['q:' + p.q];
  if (!d) { errs.push(`${p.ref}: device not found ${p.lcsc || p.q}`); continue; }
  const r = await eda.sch_SourcePrimitiveComponent.add({ ...ctx, libraryUuid: d.libraryUuid, name: d.name, x: p.x, y: p.y, designator: p.ref, rotation: p.rot || 0, mirror: !!p.mirror });
  if (!r.ok) { errs.push(`${p.ref}: add failed ${JSON.stringify(r.error)}`); continue; }
  const pid = r.value.primitiveId; created.comps.push(pid);
  if (p.fit === false) {      // drawn, but not in the parts list. update() writes all properties at once, so the others are read first
    const h = await eda.sch_SourcePrimitiveComponent.get({ ...ctx, primitiveId: pid }), pr = {}; for (const [k, w] of Object.entries((h.value || {}).properties || {})) if (!['Symbol', 'SymbolName', 'Device', 'DeviceName', 'Devices', 'Footprint', 'FootprintName', 'Footprints', 'Unique ID', 'Designator'].includes(k)) pr[k] = w;
    const q = await eda.sch_SourcePrimitiveComponent.update({ ...ctx, primitiveId: pid, properties: { ...pr, 'Add into BOM': 'no' } }); if (!q.ok) errs.push(`${p.ref}: could not be marked as not fitted ${JSON.stringify(q.error)}`);
  }
  const g = await eda.sch_SourcePin.getGeometry({ ...ctx, primitiveId: pid });
  if (!g.ok) { errs.push(`${p.ref}: geometry failed`); continue; }
  const pins = g.value;
  const usedKeys = new Set();
  const nPins = pins.length;
  for (const pin of pins) {
    let key = '#' + pin.pinNumber;
    let net = p.pins[key];
    if (net === undefined) {
      key = Object.keys(p.pins).find(k => !k.startsWith('#') && norm(k) === norm(pin.pinName));
      net = key !== undefined ? p.pins[key] : undefined;
    }
    if (net === undefined && p.def !== undefined) net = p.def;
    if (net === undefined) { errs.push(`${p.ref}: pin ${pin.pinNumber}:${pin.pinName} unassigned`); continue; }
    if (key) usedKeys.add(key);
    (pinNets[p.ref] = pinNets[p.ref] || {})[pin.pinNumber] = net;
    if (net === 'NC') {
      const nc = await eda.sch_SourcePin.setNoConnect({ ...ctx, primitiveId: pid, pinId: pin.pinId, noConnect: true });
      if (!nc.ok) errs.push(`${p.ref}.${pin.pinNumber} NC failed`);
      continue;
    }
    const bb = pin.bodyBBox;
    let dx = 0, dy = 0;
    if (pin.x < bb.minX) dx = -1; else if (pin.x > bb.maxX) dx = 1; else if (pin.y > bb.maxY) dy = 1; else if (pin.y < bb.minY) dy = -1;
    else ({ left: () => dx = -1, right: () => dx = 1, top: () => dy = 1, bottom: () => dy = -1 })[pin.side]?.();
    const L = p.stub || (nPins <= 3 ? 30 : 50);
    const ex = pin.x + dx * L, ey = pin.y + dy * L;
    const isG = GROUND.has(net), isP = POWER.has(net);
    const useFlag = (isG && dy === -1) || (isP && dy === 1);
    const kx = pin.x + dx * Math.round(L * 0.04) * 10, ky = pin.y + dy * Math.round(L * 0.04) * 10;      // on the 0.1 inch grid, otherwise the DRC warns about every net name
    const w = await eda.sch_SourcePrimitiveWire.add({ ...ctx, line: useFlag ? [pin.x, pin.y, ex, ey] : [ex, ey, kx, ky, pin.x, pin.y], net: useFlag ? undefined : net });
    if (!w.ok) { errs.push(`${p.ref}.${pin.pinNumber} wire failed ${JSON.stringify(w.error)}`); continue; }
    created.wires.push(w.value.primitiveId); seg.push([Math.min(pin.x, ex), Math.min(pin.y, ey), Math.max(pin.x, ex), Math.max(pin.y, ey), net, `${p.ref}.${pin.pinNumber}`]);
    if (useFlag) {
      const f = await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...ctx, type: isG ? 'Ground' : 'Power', net, x: ex, y: ey, rotation: 0 });
      if (!f.ok) errs.push(`${p.ref}.${pin.pinNumber} flag failed ${JSON.stringify(f.error)}`); else created.flags.push(f.value.primitiveId);
    }
  }
  for (const k of Object.keys(p.pins)) if (!usedKeys.has(k)) errs.push(`${p.ref}: key ${k} matched no pin`);
}
seg.forEach((a, i) => seg.slice(i + 1).forEach(b => { if (a[4] !== b[4] && a[0] <= b[2] && b[0] <= a[2] && a[1] <= b[3] && b[1] <= a[3]) errs.push(`${a[5]} (${a[4]}) and ${b[5]} (${b[4]}): the wires touch, move one of the parts`); }));
for (const t of (P.texts || [])) {
  const r = await eda.sch_SourcePrimitiveText.add({ ...ctx, x: t.x, y: t.y, text: t.text });
  if (r.ok) created.texts.push(r.value.primitiveId); else errs.push('text failed ' + t.text);
}
await eda.sch_SourceDocument.waitForPersistReady({ projectId: ctx.projectId, timeoutMs: 60000 });
return { page: P.page, created, errs, notRemoved: bad, pinNets };
