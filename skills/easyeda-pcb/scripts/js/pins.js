// symbol pins and footprint pads of library devices, before anything is placed. args {ids:[LCSC numbers]} ; pads in mm from the footprint origin, y down
const out = {}, K = 0.0254, rec = l => { const i = l.indexOf('||'); if (i < 0) return null; try { return [JSON.parse(l.slice(0, i)), JSON.parse(l.slice(i + 2).replace(/\|\s*$/, ''))]; } catch (e) { return null; } };
for (const id of __CLI__.args.ids) {
  const d = (await eda.lib_Device.getByLcscIds([id]) || [])[0]; if (!d) { out[id] = null; continue; }
  const j = JSON.parse(JSON.stringify(d)), f = j.footprint || {}, s = j.symbol || {}, pads = [], pins = {};
  for (const l of String(f.uuid ? await eda.lib_Footprint.getDocumentSource(f.uuid, f.libraryUuid) || '' : '').split('\n')) { const r = l.includes('"PAD"') && rec(l); if (r && r[0].type === 'PAD') { const p = r[1], q = p.defaultPad || {}; let w = q.width || 0, h = q.height || 0; if (Array.isArray(q.path)) { const n = q.path.flat(9).filter(v => typeof v === 'number'), X = n.filter((_, i) => i % 2 === 0), Y = n.filter((_, i) => i % 2); if (q.path.flat(9).every(v => typeof v === 'number' || v === 'L')) { w = Math.max(...X) - Math.min(...X); h = Math.max(...Y) - Math.min(...Y); } } pads.push([String(p.num), +(p.centerX * K).toFixed(3), +(-p.centerY * K).toFixed(3), +(w * K).toFixed(3), +(h * K).toFixed(3), p.padAngle || 0, p.hole ? 'hole' : 'smd']); } }
  for (const l of String(s.uuid ? await eda.lib_Symbol.getDocumentSource(s.uuid, s.libraryUuid).catch(() => '') || '' : '').split('\n')) { const r = /Pin (Name|Number)|"(NAME|NUMBER)"/i.test(l) && rec(l); if (!r) continue; const a = r[1], k = String(a.key || '').toUpperCase().replace('PIN ', ''), o = a.parentId || a.parent || ''; if (k === 'NAME' || k === 'NUMBER') (pins[o] = pins[o] || {})[k] = a.value; }
  let fn = f.name; if (!fn && f.uuid) try { fn = (await eda.lib_Footprint.get(f.uuid, f.libraryUuid)).name; } catch (e) { fn = ''; }
  out[id] = {name: j.name, footprint: fn || '(no name)', cls: (j.otherProperty || {})['JLCPCB Part Class'] || '', model: !!j.model3DUuid, pins: Object.values(pins).filter(p => p.NUMBER !== undefined).map(p => [String(p.NUMBER), p.NAME || '']), pads};
}
return out;
