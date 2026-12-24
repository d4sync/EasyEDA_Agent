// Read-only: the whole board as plain data (mm, front view, y down). Everything offline works from this one file.
const K = 0.0254, r = v => Math.round(v * K * 1e4) / 1e4, st = (x, k) => x['getState_' + k] ? x['getState_' + k]() : null;
const poly = p => { const q = p && (p.polygon || p); return q ? JSON.parse(JSON.stringify(q)) : null; };
const layers = (await eda.pcb_Layer.getAllLayers()).filter(l => l.layerStatus !== 0 && (l.id === 1 || l.id === 2 || (l.id >= 15 && l.id <= 46))).map(l => [l.id, l.name, l.layerStatus]);
const out = {layers, line: [], arc: [], via: [], fill: [], pour: [], region: [], pad: [], comp: [], outline: []};
for (const l of await eda.pcb_PrimitiveLine.getAll()) out.line.push([st(l,'PrimitiveId'), st(l,'Net') || '', st(l,'Layer'), r(st(l,'StartX')), r(-st(l,'StartY')), r(st(l,'EndX')), r(-st(l,'EndY')), r(st(l,'LineWidth'))]);
for (const l of await eda.pcb_PrimitiveArc.getAll()) out.arc.push([st(l,'PrimitiveId'), st(l,'Net') || '', st(l,'Layer'), r(st(l,'StartX')), r(-st(l,'StartY')), r(st(l,'EndX')), r(-st(l,'EndY')), r(st(l,'LineWidth')), st(l,'ArcAngle')]);
for (const v of await eda.pcb_PrimitiveVia.getAll()) out.via.push([st(v,'PrimitiveId'), st(v,'Net') || '', r(st(v,'X')), r(-st(v,'Y')), r(st(v,'HoleDiameter')), r(st(v,'Diameter'))]);
for (const f of await eda.pcb_PrimitiveFill.getAll()) out.fill.push([st(f,'PrimitiveId'), st(f,'Net') || '', st(f,'Layer'), poly(st(f,'ComplexPolygon'))]);
for (const f of await eda.pcb_PrimitivePour.getAll()) out.pour.push([st(f,'PrimitiveId'), st(f,'Net') || '', st(f,'Layer'), poly(st(f,'ComplexPolygon')), st(f,'PourPriority'), st(f,'PourName')]);
for (const f of await eda.pcb_PrimitiveRegion.getAll()) out.region.push([st(f,'PrimitiveId'), st(f,'Layer'), poly(st(f,'ComplexPolygon')), st(f,'RuleType'), st(f,'RegionName') || '']);
out.outline_id = []; for (const p of await eda.pcb_PrimitivePolyline.getAll()) if (st(p,'Layer') === 11) { out.outline.push(poly(st(p,'Polygon'))); out.outline_id.push(st(p,'PrimitiveId')); }
const padRow = (des, p, b) => [des, String(st(p,'PadNumber')), st(p,'Net') || '', st(p,'Layer'), r(st(p,'X')), r(-st(p,'Y')), b ? r(b.minX) : 0, b ? r(-b.maxY) : 0, b ? r(b.maxX) : 0, b ? r(-b.minY) : 0,
  st(p,'Hole'), st(p,'Pad'), st(p,'Rotation') || 0, st(p,'Metallization') !== false, st(p,'PrimitiveId')];
const seen = new Set(); out.fp = {};      // openings that belong to a footprint (pegs of connectors): the board itself does not list them
for (const c of await eda.pcb_PrimitiveComponent.getAll()) {
  const id = st(c,'PrimitiveId'), des = st(c,'Designator'), b = await eda.pcb_Primitive.getPrimitivesBBox([id]);
  out.comp.push([des, st(c,'Layer'), r(st(c,'X')), r(-st(c,'Y')), st(c,'Rotation') || 0, b ? r(b.minX) : 0, b ? r(-b.maxY) : 0, b ? r(b.maxX) : 0, b ? r(-b.minY) : 0, st(c,'SupplierId') || '', st(c,'ManufacturerId') || '', (st(c,'Footprint') || {}).name || '']);
  const f = st(c,'Footprint') || {};
  if (f.uuid && !(f.uuid in out.fp)) { out.fp[f.uuid] = null; try { const T = String(await eda.lib_Footprint.getDocumentSource(f.uuid, f.libraryUuid || __CLI__.args.project) || '').split('\n').map(l => { const i = l.indexOf('||'); try { return i < 0 ? null : [JSON.parse(l.slice(0, i)).type, JSON.parse(l.slice(i + 2).replace(/\|\s*$/, ''))]; } catch (e) { return null; } }).filter(x => x);
    const cut = T.filter(x => x[0] === 'FILL' && x[1].layerId === 12).flatMap(x => Array.isArray(x[1].path[0]) ? x[1].path : [x[1].path]); if (cut.length) out.fp[f.uuid] = {cut, pads: T.filter(x => x[0] === 'PAD').map(x => [String(x[1].num), x[1].centerX, x[1].centerY])}; } catch (e) {} }
  out.comp[out.comp.length - 1].push(f.uuid || '');
  for (const p of (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []) { seen.add(st(p,'PrimitiveId')); out.pad.push(padRow(des, p, await eda.pcb_Primitive.getPrimitivesBBox([st(p,'PrimitiveId')]))); }
}
for (const p of await eda.pcb_PrimitivePad.getAll()) if (st(p,'PrimitiveType') === 'Pad' && !seen.has(st(p,'PrimitiveId'))) out.pad.push(padRow('', p, await eda.pcb_Primitive.getPrimitivesBBox([st(p,'PrimitiveId')])));
try { out.pairs = (await eda.pcb_Drc.getAllDifferentialPairs()).map(d => [d.name, d.positiveNet, d.negativeNet]); } catch (e) { out.pairs = []; }
return out;
